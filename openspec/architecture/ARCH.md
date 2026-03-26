# 系统架构说明 (ARCH)

## 🏗️ 总体架构

本项目采用经典的 **Django MVT (Model-View-Template)** 架构。

### 1. 逻辑分层
- **Models (Data Layer)**: 位于 `inventory/models.py` 及 `inventory/models/` 目录。定义了商品、库存、会员、销售等核心实体。
- **Views (Service/Logic Layer)**: 位于 `inventory/views/`。包含收银台、报表、系统设置等逻辑。
- **Templates (Presentation Layer)**: 位于 `inventory/templates/`。使用 Django Template 引擎配合 Bootstrap 5 渲染。

### 2. 技术栈
- **后端**: Python 3.12 + Django 6.0 (升级后)。
- **数据库**: SQLite (默认)。
- **前端**: HTML5, Vanilla JavaScript, Bootstrap 5, Crispy Forms。
- **其他**: Pillow (图片处理), openpyxl (Excel 导入导出), Faker (模拟数据)。

## 📁 目录结构约定

- `inventory/`: 核心业务逻辑应用。
- `project/`: 项目配置文件。
- `static/`: 静态资源（CSS, JS, Images）。
- `media/`: 用户上传的媒体文件。
- `openspec/`: 规范驱动开发文档。
