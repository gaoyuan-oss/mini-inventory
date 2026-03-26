from django.db import models
from django.contrib.auth.models import User

from .product import Product
from .member import Member


class Sale(models.Model):
    """
    销售单模型
    """
    PAYMENT_METHODS = [
        ('cash', '现金'),
        ('wechat', '微信'),
        ('alipay', '支付宝'),
        ('card', '银行卡'),
        ('balance', '账户余额/会员卡'),
        ('mixed', '混合支付'),
        ('other', '其他')
    ]
    
    STATUS_CHOICES = [
        ('PENDING', '待支付/挂单'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
        ('PARTIAL_REFUNDED', '部分退款'),
        ('REFUNDED', '整单退款'),
    ]
    
    member = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='会员')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='总金额')
    final_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='应付金额')
    points_earned = models.IntegerField(default=0, verbose_name='获得积分')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash', verbose_name='主支付方式')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='COMPLETED', verbose_name='订单状态')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    operator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='操作员')
    remark = models.TextField(blank=True, verbose_name='备注')

    @property
    def total_quantity(self):
        return sum(item.quantity for item in self.items.all())

    def update_total_amount(self):
        self.total_amount = sum(item.subtotal for item in self.items.all())
        return self.total_amount
    
    def save(self, *args, **kwargs):
        # 确保total_amount不为None且为有效值
        if self.total_amount is None:
            self.total_amount = 0
        
        self.final_amount = self.total_amount
        super().save(*args, **kwargs)
        
    class Meta:
        verbose_name = '销售单'
        verbose_name_plural = '销售单'

    def __str__(self):
        return f'销售单 #{self.id} - {self.created_at.strftime("%Y-%m-%d %H:%M")}'


class SalePayment(models.Model):
    """
    销售单支付记录，用于支持组合支付
    """
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='payments', verbose_name='销售单')
    payment_method = models.CharField(max_length=20, choices=Sale.PAYMENT_METHODS, verbose_name='支付方式')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='支付金额')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='支付时间')

    class Meta:
        verbose_name = '支付记录'
        verbose_name_plural = '支付记录'

    def __str__(self):
        return f'{self.sale.id} - {self.get_payment_method_display()}: {self.amount}'


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name='items', verbose_name='销售单')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name='商品')
    quantity = models.IntegerField(verbose_name='数量')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='原价')
    actual_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='实收单价')
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='小计')
    
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.quantity <= 0:
            raise ValidationError('数量必须大于0')
    
    def save(self, *args, **kwargs):
        # 简化逻辑：实收单价即为商品单价（移除折扣支持）
        if self.price is not None:
            self.actual_price = self.price
        elif self.actual_price is None:
            self.actual_price = 0
            
        # 计算小计
        self.subtotal = self.quantity * self.actual_price
        
        # 保存SaleItem
        super().save(*args, **kwargs)
        
        # 更新Sale的总金额
        self.sale.update_total_amount()
        self.sale.save()
        
        # 更新库存
        from .inventory import update_inventory
        update_inventory(
            product=self.product,
            quantity=-self.quantity,  # 负数表示减少库存
            transaction_type='OUT',
            operator=self.sale.operator,
            notes=f'销售单 #{self.sale.id}'
        )
    
    class Meta:
        verbose_name = '销售明细'
        verbose_name_plural = '销售明细'
    
    def __str__(self):
        return f'{self.product.name} x {self.quantity}'


class SaleRefund(models.Model):
    """退款单模型"""
    REFUND_TYPE_CHOICES = [
        ('FULL', '整单退款'),
        ('PARTIAL', '部分退款'),
    ]

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='refunds', verbose_name='原销售单')
    refund_type = models.CharField(max_length=10, choices=REFUND_TYPE_CHOICES, verbose_name='退款类型')
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='退款金额')
    reason = models.TextField(blank=True, default='', verbose_name='退款原因')
    operator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='操作员')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='退款时间')

    class Meta:
        verbose_name = '退款单'
        verbose_name_plural = '退款单'
        ordering = ['-created_at']

    def __str__(self):
        return f'退款单 #{self.id} - 原单#{self.sale.id}'


class SaleRefundItem(models.Model):
    """退款商品明细"""
    refund = models.ForeignKey(SaleRefund, on_delete=models.CASCADE, related_name='items', verbose_name='退款单')
    sale_item = models.ForeignKey(SaleItem, on_delete=models.CASCADE, verbose_name='原销售明细')
    quantity = models.IntegerField(verbose_name='退货数量')
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='退款金额')

    class Meta:
        verbose_name = '退款商品明细'
        verbose_name_plural = '退款商品明细'

    def __str__(self):
        return f'{self.sale_item.product.name} x {self.quantity}'