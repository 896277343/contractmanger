from django.contrib import admin
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponseNotAllowed, JsonResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.templatetags.static import static
from .forms import ContractAdminForm, LineItemAdminForm, MaterialAdminForm, OutboundItemAdminForm, ReceiptAdminForm, ShipmentAdminForm
from .models import AuditEvent, Contract, CustomerProfile, LineItem, Material, OAFlow, OutboundItem, Receipt, Shipment
from .geography import COUNTRIES, find_country


CUSTOMER_FIELDS = ("customer_category", "inquiry_source", "country", "industry", "business_type", "customs_declared")


def versioned_script(filename):
    digest = hashlib.sha256((Path(__file__).parent / "static" / "contracts" / filename).read_bytes()).hexdigest()[:12]
    return f"{static(f'contracts/{filename}')}?v={digest}"


def customer_key(name):
    return " ".join(name.split()).casefold()


def can_manage_line_rows(user):
    return user.is_superuser or user.groups.filter(name="信息处理员").exists()


def field_changes(instance, fields, old=None):
    changes = []
    for name in fields:
        field = instance._meta.get_field(name)
        before = getattr(old, name) if old is not None else None
        after = getattr(instance, name)
        if old is None or before != after:
            changes.append(f"{field.verbose_name}：{before if before not in (None, '') else '（空）'} → {after if after not in (None, '') else '（空）'}")
    return "；".join(changes)


def inline_delete_button(kind, obj):
    if not obj or not obj.pk:
        return ""
    url = reverse("admin:contracts_contract_delete_inline", args=(kind, obj.contract_id, obj.pk))
    return format_html('<button type="button" class="button inline-delete-now" data-url="{}">立即删除</button>', url)


class LineInline(admin.TabularInline):
    model = LineItem
    form = LineItemAdminForm
    extra = 0
    fields = ("position", "product_name", "product_category", "product_subcategory", "model", "supplier", "purchase_price", "quantity", "unit", "sale_price", "line_amount", "notes", "delete_now")
    readonly_fields = ("delete_now",)
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return can_manage_line_rows(request.user) and super().has_add_permission(request, obj)

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        if not can_manage_line_rows(request.user):
            fields.remove("delete_now")
        return fields

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        if can_manage_line_rows(request.user):
            return formset
        base_form = formset.form

        class ImportedPriceForm(base_form):
            def __init__(self, *args, **form_kwargs):
                super().__init__(*args, **form_kwargs)
                if "sale_price" in self.fields:
                    self.fields["sale_price"].disabled = True
                    self.fields["sale_price"].help_text = "使用导入的销售单价；如需调整，请联系管理员。"

        formset.form = ImportedPriceForm
        return formset

    @admin.display(description="操作")
    def delete_now(self, obj):
        return inline_delete_button("line", obj)


class MaterialInline(admin.TabularInline):
    model = Material
    form = MaterialAdminForm
    extra = 0
    fields = ("position", "code", "name", "specification", "quantity", "unit", "technical_parameters", "supply_requirement", "stock_status", "production_order", "delete_now")
    readonly_fields = ("delete_now",)
    can_delete = False

    @admin.display(description="操作")
    def delete_now(self, obj):
        return inline_delete_button("material", obj)


class OutboundInline(admin.TabularInline):
    model = OutboundItem
    form = OutboundItemAdminForm
    extra = 0
    classes = ("collapse",)
    readonly_fields = ("source_oa_number", "source_sha256", "source_position")


class ShipmentInline(admin.TabularInline):
    model = Shipment
    form = ShipmentAdminForm
    extra = 0
    fields = ("shipped_on", "tracking", "notes")


class ReceiptInline(admin.TabularInline):
    model = Receipt
    form = ReceiptAdminForm
    extra = 0


class OAFlowInline(admin.TabularInline):
    model = OAFlow
    extra = 0
    classes = ("collapse",)
    fields = ("number", "source", "created_at", "delete_now")
    readonly_fields = ("source", "created_at", "delete_now")
    can_delete = False

    @admin.display(description="操作")
    def delete_now(self, obj):
        return inline_delete_button("flow", obj)


class AuditEventInline(admin.TabularInline):
    model = AuditEvent
    extra = 0
    fields = ("at", "actor", "action", "detail")
    readonly_fields = fields
    can_delete = False
    show_change_link = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    form = ContractAdminForm
    fieldsets = (
        ("合同信息", {"fields": ("oa_number", "contract_number", "signed_on", "business_type", "salesperson", "customer_name", "customer_category", "inquiry_source", "country", "continent", "industry", "currency", "amount", "freight", "exchange_rate", "agreed_ship_on", "payment_method", "progress", "progress_detail", "customs_declared", "notes")}),
        ("其他业务信息", {"fields": ("invoice_on", "invoice_type", "purchase_invoiced", "sales_invoiced"), "classes": ("collapse",)}),
        ("OA及联系信息（点击展开）", {"fields": ("customer_contract_number", "oa_signer", "email", "source_filename", "source_sha256"), "classes": ("collapse",)}),
    )
    class Media:
        js = tuple(versioned_script(filename) for filename in ("country.js", "contract_defaults.js", "line_totals.js", "product_taxonomy.js", "inline_delete.js", "error_summary.js", "customer_defaults.js"))
        css = {"all": ("contracts/admin_fields.css",)}
    readonly_fields = ("continent",)
    list_display = ("contract_number", "oa_numbers_display", "customer_name", "salesperson", "signed_on", "country", "continent", "currency", "amount")
    list_filter = ("business_type", "currency", "country", "signed_on")
    search_fields = ("contract_number", "oa_number", "oa_flows__number", "customer_name", "salesperson__username")
    inlines = [ReceiptInline, ShipmentInline, LineInline, MaterialInline, OutboundInline, AuditEventInline, OAFlowInline]
    actions = None

    def get_urls(self):
        custom = [
            path("customer-defaults/", self.admin_site.admin_view(self.customer_defaults_view), name="contracts_contract_customer_defaults"),
            path("<str:kind>/<int:contract_id>/<int:row_id>/delete-inline/", self.admin_site.admin_view(self.delete_inline_view), name="contracts_contract_delete_inline"),
        ]
        return custom + super().get_urls()

    def customer_defaults_view(self, request):
        if not (self.has_add_permission(request) or self.has_change_permission(request)):
            raise PermissionDenied
        name = (request.POST.get("customer_name", "") if request.method == "POST" else request.GET.get("customer_name", "")).strip()
        if not name or len(name) > 200:
            return JsonResponse({"error": "请先填写客户公司名称"}, status=400)
        key = customer_key(name)
        if request.method == "GET":
            profile = CustomerProfile.objects.filter(name_key=key).first()
            if profile:
                return JsonResponse({"found": True, "source": "客户默认资料", "values": {field: getattr(profile, field) for field in CUSTOMER_FIELDS}})
            previous = self.get_queryset(request).filter(customer_name__iexact=name)
            current_id = request.GET.get("contract_id", "")
            if current_id.isdigit():
                previous = previous.exclude(pk=int(current_id))
            previous = previous.order_by("-updated_at", "-pk").first()
            if previous:
                return JsonResponse({"found": True, "source": "已有合同", "values": {field: getattr(previous, field) for field in CUSTOMER_FIELDS}})
            return JsonResponse({"found": False})
        if request.method != "POST":
            return HttpResponseNotAllowed(["GET", "POST"])
        values = {field: request.POST.get(field, "").strip() for field in CUSTOMER_FIELDS if field != "customs_declared"}
        labels = {field: str(CustomerProfile._meta.get_field(field).verbose_name) for field in CUSTOMER_FIELDS}
        missing = [labels[field] for field, value in values.items() if not value]
        if missing:
            return JsonResponse({"error": "未收到以下字段：" + "、".join(missing) + "。若页面已填写，请强制刷新后重试。"}, status=400)
        oversized = [labels[field] for field, value in values.items() if len(value) > 100]
        if oversized:
            return JsonResponse({"error": "字段过长：" + "、".join(oversized)}, status=400)
        customs = request.POST.get("customs_declared", "").lower()
        if values["business_type"] not in ("内销", "外销") or customs not in ("true", "false"):
            return JsonResponse({"error": "请选择有效业务类型及是否报关"}, status=400)
        values["customs_declared"] = customs == "true"
        code = find_country(values["country"])
        if not code:
            return JsonResponse({"error": "请选择有效国家"}, status=400)
        values["country"] = COUNTRIES[code]["name"]
        CustomerProfile.objects.update_or_create(name_key=key, defaults={"customer_name": name, **values})
        return JsonResponse({"saved": True, "values": values})

    def delete_inline_view(self, request, kind, contract_id, row_id):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        model = {"line": LineItem, "material": Material, "flow": OAFlow}.get(kind)
        if model is None:
            raise Http404("未知明细类型")
        if kind == "line" and not can_manage_line_rows(request.user):
            raise PermissionDenied
        contract = Contract.objects.filter(pk=contract_id).first()
        if contract is None:
            raise Http404("合同不存在")
        if not self.has_change_permission(request, contract):
            raise PermissionDenied
        with transaction.atomic():
            row = model.objects.filter(pk=row_id, contract_id=contract_id).first()
            if row is None:
                raise Http404("明细不存在")
            if kind == "line":
                label = row.product_name or row.model or f"行号 {row.position}"
            elif kind == "material":
                label = row.name or row.code or f"行号 {row.position}"
            else:
                label = row.number
            detail = f"{model._meta.verbose_name} #{row.pk}；{label}；立即删除，可重新同步 OA 补回"
            row.delete()
            if kind == "flow" and contract.oa_number == row.number:
                contract.oa_number = contract.oa_flows.order_by("created_at", "id").values_list("number", flat=True).first()
                contract.save(update_fields=["oa_number", "updated_at"])
            AuditEvent.objects.create(contract=contract, actor=request.user, action=f"{model._meta.verbose_name}删除", detail=detail)
        return JsonResponse({"deleted": True})

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        if "continent" in fields:
            fields.remove("continent")
            fields.insert(fields.index("country") + 1, "continent")
        return fields

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and not (request.user.is_superuser or request.user.groups.filter(name="信息处理员").exists()):
            fields.append("salesperson")
        return fields

    def save_formset(self, request, form, formset, change):
        model = formset.model
        if model is LineItem and not can_manage_line_rows(request.user):
            if any(row.has_changed() and (not row.instance.pk or row.cleaned_data.get("DELETE")) for row in formset.forms):
                raise PermissionDenied("业务员只能编辑已有产品行，新增或删除请联系管理员。")
        changes = []
        for row_form in formset.forms:
            if not row_form.is_valid() or not row_form.has_changed():
                continue
            instance = row_form.instance
            old = model.objects.filter(pk=instance.pk).first() if instance.pk else None
            if row_form.cleaned_data.get("DELETE"):
                if old:
                    fields = [f.name for f in model._meta.fields if f.name not in ("id", "contract")]
                    changes.append(("删除", f"{model._meta.verbose_name} #{old.pk}：" + field_changes(old, fields)))
            else:
                fields = [name for name in row_form.changed_data if name != "DELETE"]
                detail = field_changes(instance, fields, old)
                if detail:
                    changes.append(("修改" if old else "新增", f"{model._meta.verbose_name} #{old.pk if old else '新'}：{detail}"))
        super().save_formset(request, form, formset, change)
        for action, detail in changes:
            AuditEvent.objects.create(contract=form.instance, actor=request.user, action=f"{model._meta.verbose_name}{action}", detail=detail)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset if request.user.is_superuser or request.user.groups.filter(name__in=["信息处理员", "领导"]).exists() else queryset.filter(salesperson=request.user)

    def has_change_permission(self, request, obj=None):
        if not super().has_change_permission(request, obj):
            return False
        return obj is None or request.user.is_superuser or obj.salesperson_id == request.user.id or request.user.groups.filter(name="信息处理员").exists()

    def has_view_permission(self, request, obj=None):
        if not super().has_view_permission(request, obj):
            return False
        return obj is None or request.user.is_superuser or obj.salesperson_id == request.user.id or request.user.groups.filter(name__in=["信息处理员", "领导"]).exists()

    def save_model(self, request, obj, form, change):
        old = Contract.objects.filter(pk=obj.pk).first() if change else None
        if not change and not (request.user.is_superuser or request.user.groups.filter(name="信息处理员").exists()):
            obj.salesperson = request.user
        super().save_model(request, obj, form, change)
        if obj.oa_number:
            OAFlow.objects.get_or_create(contract=obj, number=obj.oa_number, defaults={"source": "后台录入"})
        fields = [name for name in form.changed_data if name != "salesperson" or not change]
        detail = field_changes(obj, fields, old)
        if not change or detail:
            AuditEvent.objects.create(contract=obj, actor=request.user, action="合同修改" if change else "合同新建", detail=detail)

    def has_delete_permission(self, request, obj=None):
        if not request.user.is_active or not request.user.is_staff:
            return False
        manager = request.user.is_superuser or request.user.groups.filter(name="信息处理员").exists()
        salesperson = request.user.groups.filter(name="业务员").exists()
        if not (manager or salesperson):
            return False
        return obj is None or manager or obj.salesperson_id == request.user.pk

    def get_deleted_objects(self, objs, request):
        objects = list(objs)
        if any(not self.has_delete_permission(request, obj) for obj in objects):
            raise PermissionDenied
        deleted, model_count, perms_needed, protected = super().get_deleted_objects(objects, request)
        # Contract deletion explicitly includes its own dependent records.
        # AuditEvent is otherwise read-only, including in its separate admin.
        return deleted, model_count, set(), protected

    def delete_model(self, request, obj):
        if not self.has_delete_permission(request, obj):
            raise PermissionDenied
        database = settings.DATABASES["default"]
        if database["ENGINE"] != "django.db.backends.sqlite3":
            raise PermissionDenied("当前删除备份仅支持 SQLite，请联系管理员。")
        source = Path(database["NAME"]).resolve()
        if not source.is_file():
            raise PermissionDenied("数据库文件不存在，已停止删除。")
        destination_dir = Path(settings.BASE_DIR) / "data" / "backups"
        destination_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination = destination_dir / f"before-contract-delete-{obj.pk}-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3"
        try:
            with sqlite3.connect(source) as original, sqlite3.connect(destination) as backup:
                original.backup(backup)
                result = backup.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise ValueError("备份完整性校验失败")
            destination.chmod(0o600)
        except Exception as exc:
            destination.unlink(missing_ok=True)
            raise PermissionDenied("备份失败，已停止删除，请联系管理员检查备份目录。") from exc
        super().delete_model(request, obj)


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("contract", "actor", "action", "detail", "at")
    readonly_fields = ("contract", "actor", "action", "detail", "at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset if request.user.is_superuser or request.user.groups.filter(name__in=["信息处理员", "领导"]).exists() else queryset.filter(contract__salesperson=request.user)
