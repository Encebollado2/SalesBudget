from django.contrib.admin.apps import AdminConfig


class SalesBudgetAdminConfig(AdminConfig):

    default_site = "config.admin_site.SalesBudgetAdminSite"