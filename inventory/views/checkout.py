from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from decimal import Decimal
import json

from inventory.models import (
    Sale, SaleItem, SalePayment, 
    Product, Inventory, InventoryTransaction, 
    Member, MemberTransaction, MemberLevel
)

@login_required
def checkout_main(request):
    """
    收银台主页
    """
    context = {
        'member_levels': MemberLevel.objects.all(),
        # 预加载一些基础数据或挂单数量
        'pending_orders_count': Sale.objects.filter(status='PENDING').count()
    }
    return render(request, 'inventory/checkout/main.html', context)

@login_required
def api_get_product(request):
    """
    通过条码或名称获取商品信息 (AJAX)
    """
    query = request.GET.get('query', '')
    if not query:
        return JsonResponse({'success': False, 'message': '请输入查询内容'})
    
    products = Product.objects.filter(
        models.Q(code__iexact=query) | 
        models.Q(name__icontains=query)
    ).select_related('category')
    
    if not products.exists():
        return JsonResponse({'success': False, 'message': '未找到相关商品'})
    
    # 如果找到多个，返回选择列表，如果只找到一个，直接返回详情
    if products.count() > 1:
        data = [{
            'id': p.id,
            'name': p.name,
            'code': p.code,
            'price': float(p.price),
            'stock': p.inventory.quantity if hasattr(p, 'inventory') else 0
        } for p in products[:10]]
        return JsonResponse({'success': True, 'type': 'list', 'data': data})
    
    p = products.first()
    inventory_qty = p.inventory.quantity if hasattr(p, 'inventory') else 0
    
    return JsonResponse({
        'success': True, 
        'type': 'single', 
        'data': {
            'id': p.id,
            'name': p.name,
            'code': p.code,
            'price': float(p.price),
            'stock': inventory_qty
        }
    })

@login_required
@transaction.atomic
def api_submit_order(request):
    """
    提交并结算订单 (支持组合支付和详尽折扣)
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持 POST 请求'})
    
    try:
        data = json.loads(request.body)
        items_data = data.get('items', [])
        payments_data = data.get('payments', [])
        member_id = data.get('member_id')
        # 1. 创建销售主单
        sale = Sale.objects.create(
            operator=request.user,
            status='PENDING', # 先设为待处理
            total_amount=0,
            final_amount=0
        )
        
        if member_id:
            sale.member = Member.objects.get(id=member_id)
        
        total_before_order_discount = Decimal(0)
        
        # 2. 创建销售明细
        for item in items_data:
            product = Product.objects.get(id=item['product_id'])
            qty = int(item['quantity'])
            # 原价直接作为实收价
            item_price = Decimal(str(item.get('price', product.price)))
            
            sale_item = SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=qty,
                price=item_price
            )
            total_before_order_discount += sale_item.subtotal
        
        # 3. 计算整单最终金额
        sale.total_amount = total_before_order_discount
        sale.final_amount = total_before_order_discount
        
        # 4. 处理支付流水
        total_paid = Decimal(0)
        for pay in payments_data:
            method = pay['method']
            amount = Decimal(str(pay['amount']))
            
            if amount <= 0: continue
            
            # 会员余额扣款校验
            if method == 'balance' and sale.member:
                if sale.member.balance < amount:
                    raise ValueError(f"会员余额不足 (当前可用: {sale.member.balance})")
                
                # 扣除余额并记录交易
                sale.member.balance -= amount
                sale.member.save()
                
                MemberTransaction.objects.create(
                    member=sale.member,
                    transaction_type='PURCHASE',
                    balance_change=-amount,
                    description=f"收银消费扣款，单号: {sale.id}",
                    related_object_id=sale.id,
                    related_object_type='Sale'
                )
            
            SalePayment.objects.create(
                sale=sale,
                payment_method=method,
                amount=amount
            )
            total_paid += amount
            
        # 5. 校验支付总额 (允许找零，但必须 >= 应付)
        if total_paid < sale.final_amount:
            raise ValueError(f"支付金额不足 (已付: {total_paid}, 应付: {sale.final_amount})")
        
        # 6. 完成订单
        sale.status = 'COMPLETED'
        # 如果有会员，更新积分
        if sale.member:
            sale.points_earned = int(sale.final_amount)
            sale.member.points += sale.points_earned
            sale.member.purchase_count += 1
            sale.member.total_spend += sale.final_amount
            sale.member.save()
            
        sale.save()
        
        return JsonResponse({
            'success': True, 
            'sale_id': sale.id, 
            'change': float(total_paid - sale.final_amount) if total_paid > sale.final_amount else 0
        })

    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)})

@login_required
@transaction.atomic
def api_park_order(request):
    """
    挂单保存逻辑 (保存为 PENDING 状态)
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持 POST 请求'})
    
    try:
        data = json.loads(request.body)
        items_data = data.get('items', [])
        member_id = data.get('member_id')
        # 1. 创建销售主单 (状态设为 PENDING)
        sale = Sale.objects.create(
            operator=request.user,
            status='PENDING',
            total_amount=0,
            final_amount=0
        )
        
        if member_id:
            sale.member = Member.objects.get(id=member_id)

        # 2. 保存明细
        for item in items_data:
            Product.objects.get(id=item['product_id'])
            SaleItem.objects.create(
                sale=sale,
                product_id=item['product_id'],
                quantity=int(item['quantity']),
                price=Decimal(str(item.get('price', 0)))
            )
        
        sale.update_total_amount()
        sale.save()
        
        return JsonResponse({'success': True, 'sale_id': sale.id})
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)})

@login_required
def api_get_parked_orders(request):
    """
    获取挂单列表
    """
    orders = Sale.objects.filter(status='PENDING').order_by('-created_at')
    data = [{
        'id': o.id,
        'time': o.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        'total': float(o.total_amount),
        'items_count': o.total_quantity,
        'member': o.member.name if o.member else '普通顾客'
    } for o in orders]
    return JsonResponse({'success': True, 'data': data})

@login_required
@transaction.atomic
def api_refund_order(request):
    """
    退款逻辑 (原路退回)
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持 POST 请求'})
    
    try:
        data = json.loads(request.body)
        sale_id = data.get('sale_id')
        sale = get_object_or_404(Sale, id=sale_id)
        
        if sale.status == 'REFUNDED':
            return JsonResponse({'success': False, 'message': '订单已退款过'})
        
        # 1. 处理支付原路退回
        for payment in sale.payments.all():
            if payment.payment_method == 'balance' and sale.member:
                # 退回余额
                sale.member.balance += payment.amount
                sale.member.save()
                
                MemberTransaction.objects.create(
                    member=sale.member,
                    transaction_type='REFUND',
                    balance_change=payment.amount,
                    description=f"收银单退款返还，单号: {sale.id}",
                    related_object_id=sale.id,
                    related_object_type='Sale'
                )
            
            # 其他支付方式目前仅记录流水，无需实际外部对接
        
        # 2. 积分冲抵
        if sale.member:
            sale.member.points -= sale.points_earned
            sale.member.purchase_count -= 1
            sale.member.total_spend -= sale.final_amount
            sale.member.save()
            
        # 3. 恢复库存 (在 SaleItem.save 中已有相关逻辑，但手动回滚更清晰)
        # 注意：现有代码中 SaleItem.save 的更新库存逻辑是减少库存
        # 退款时我们需要增加库存
        for item in sale.items.all():
            InventoryTransaction.objects.create(
                product=item.product,
                transaction_type='IN',
                quantity=item.quantity,
                operator=request.user,
                notes=f"销售单退款恢复库存，单号: {sale.id}"
            )
            inv = Inventory.objects.get(product=item.product)
            inv.quantity += item.quantity
            inv.save()
            
        # 4. 更新订单状态
        sale.status = 'REFUNDED'
        sale.save()
        
        return JsonResponse({'success': True, 'message': '退款成功'})
    except Exception as e:
        return JsonResponse({'success': False, 'message': f"退款失败: {str(e)}"})

@login_required
def api_get_parked_detail(request, sale_id):
    """
    恢复挂单：获取详情
    """
    sale = get_object_or_404(Sale, id=sale_id, status='PENDING')
    items = [{
        'product_id': i.product.id,
        'name': i.product.name,
        'code': i.product.code,
        'price': float(i.price),
        'quantity': i.quantity,
        'subtotal': float(i.subtotal)
    } for i in sale.items.all()]
    
    data = {
        'id': sale.id,
        'member_id': sale.member.id if sale.member else None,
        'member_name': sale.member.name if sale.member else None,
        'items': items
    }
    
    # 获取详情后，实际上我们可以选择直接把这个挂单删掉（或者结算时再改状态）
    # 为了简化，前端恢复后结算时会带上这个 sale_id
    return JsonResponse({'success': True, 'data': data})
