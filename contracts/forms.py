from django import forms
from django.utils.html import format_html, format_html_join
from django.templatetags.static import static
from django.urls import reverse
from calendar import monthrange
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .models import Contract, LineItem, Material, OutboundItem, Receipt, Shipment
from .geography import COUNTRIES, find_country
from .product_taxonomy import CATEGORY_SUBCATEGORIES, MODEL_KEYWORDS, category_for, match_model


OPTIONS = {
    "business_type": ["内销", "外销"],
    "customer_category": ["最终用户", "经销商", "授权代理商", "EPC/系统集成商", "同行/OEM", "科研院所/高校", "其他"],
    "inquiry_source": ["展会", "老客户转介绍", "客户主动询价", "自行开发", "其他", "百度", "谷歌", "站群"],
    "product_category": list(CATEGORY_SUBCATEGORIES),
    "product_subcategory": list(dict.fromkeys(value for values in CATEGORY_SUBCATEGORIES.values() for value in values)),
    "currency": ["人民币", "美元", "欧元", "美金"],
    "industry": ["电力与电气", "石油化工", "冶金钢铁", "环保水务", "电子制造", "科研院所及高校", "新能源", "其他"],
    "payment_method": ["阿里", "公账", "私账"],
    "progress": ["生产中", "生产完成", "已发货/或部分发货", "全部结束"],
}


def choice_field(model_field, values, current=""):
    choices = [("", "---------")] + [(value, value) for value in values]
    if current and current not in values:
        choices.append((current, f"{current}（已有值）"))
    return forms.ChoiceField(label=model_field.verbose_name, choices=choices, required=False)


def three_months_after(value: date) -> date:
    month_index = value.year * 12 + value.month - 1 + 3
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    return date(year, month, min(value.day, monthrange(year, month)[1]))


class CountryCodeInput(forms.TextInput):
    def render(self, name, value, attrs=None, renderer=None):
        attrs = {**(attrs or {}), "autocomplete": "off", "placeholder": "输入国家拼音、英文名或 US 等代码", "data-country-source": static("contracts/geography.json")}
        widget = super().render(name, value, attrs, renderer)
        return format_html('{}<div id="country-suggestions" role="listbox"></div><span id="country-continent-preview" class="help"></span>', widget)


class ContractAdminForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = "__all__"
        exclude = ("status",)
        widgets = {
            "country": CountryCodeInput,
            "notes": forms.Textarea(attrs={"rows": 1, "style": "min-height:34px;max-width:560px;width:100%;box-sizing:border-box"}),
            "progress_detail": forms.Textarea(attrs={"rows": 1, "style": "min-height:34px;max-width:560px;width:100%;box-sizing:border-box"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.fields:
            return
        for name in ("business_type", "customer_category", "inquiry_source", "currency", "industry", "payment_method", "progress"):
            current = getattr(self.instance, name, "")
            if name == "customer_category" and current == "自行开发":
                current = ""
            self.fields[name] = choice_field(Contract._meta.get_field(name), OPTIONS[name], current)
        self.fields["invoice_type"] = choice_field(Contract._meta.get_field("invoice_type"), ["增值税专票", "增值税普票"], self.instance.invoice_type)
        for name in ("oa_number", "signed_on", "contract_number", "customer_category", "inquiry_source", "industry", "payment_method", "progress", "country", "agreed_ship_on"):
            self.fields[name].required = True
        self.fields["amount"].required = False
        self.fields["amount"].disabled = True
        self.fields["freight"].disabled = True
        self.fields["customs_declared"].required = True
        self.fields["country"].help_text = "输入国家拼音、英文名称或两位代码（如 taiguo、Thailand、TH），选中后填写英文国名。"
        self.fields["customer_name"].widget.attrs["data-defaults-url"] = reverse("admin:contracts_contract_customer_defaults")
        self.fields["customer_name"].help_text = "读取或保存客户类别、询盘来源、国家、行业、业务类型及是否报关。OA 已填好名称时，点击“读取客户默认资料”，核对后保存合同。"
        self.fields["business_type"].help_text = "默认外销（正式报关）；内销业务请自行改选。"
        self.fields["payment_method"].help_text = "默认公账；通过阿里或私账收款时请改选对应方式。"
        self.fields["customer_category"].help_text = "默认最终用户；经销商、代理商等请按实际情况改选。"
        self.fields["amount"].help_text = "由下方 Line items 的行金额(原币)小计自动生成，不可修改。"
        self.fields["freight"].help_text = "由商品名称包含“运费”的 Line items 行金额(原币)自动汇总。"
        self.fields["exchange_rate"].help_text = "仅作记录，不参与金额和统计计算。"
        self.fields["progress"].help_text = "默认生产中；生产完成、发货或全部结束后请按实际状态更新。"
        self.fields["agreed_ship_on"].help_text = "默认合同签订日期后三个自然月；可按合同约定修改。"
        self.fields["customs_declared"].help_text = "外销默认是；内销默认否，可按实际报关情况修改。"
        if not self.is_bound:
            for name, default in (("business_type", "外销"), ("payment_method", "公账"), ("customer_category", "最终用户"), ("progress", "生产中"), ("industry", "电力与电气"), ("inquiry_source", "谷歌")):
                if not getattr(self.instance, name, None):
                    self.initial[name] = default
            if not self.instance.agreed_ship_on and self.instance.signed_on:
                self.initial["agreed_ship_on"] = three_months_after(self.instance.signed_on)
            if self.instance.customs_declared is None:
                self.initial["customs_declared"] = (self.instance.business_type or "外销") == "外销"
        self.fields["agreed_ship_on"].widget.attrs["data-saved-value"] = "1" if self.instance.agreed_ship_on else "0"
        self.fields["customs_declared"].widget.attrs["data-saved-value"] = "1" if self.instance.customs_declared is not None else "0"
        self.fields["industry"].help_text = "默认电力与电气；其他行业请按客户实际情况改选。"
        self.fields["inquiry_source"].help_text = "默认谷歌；自行开发、展会、介绍或其他渠道请改选。"

    def clean_customs_declared(self):
        value = self.cleaned_data["customs_declared"]
        if value is None:
            raise forms.ValidationError("请选择是否报关。")
        return value

    def clean_country(self):
        value = self.cleaned_data["country"].strip()
        if not value:
            return value
        if value == self.instance.country:
            return value
        code = find_country(value)
        if not code:
            raise forms.ValidationError("请选择有效国家；可输入拼音、英文名称或两位代码。")
        return COUNTRIES[code]["name"]


class LineItemAdminForm(forms.ModelForm):
    class Meta:
        model = LineItem
        fields = "__all__"
        widgets = {"notes": forms.Textarea(attrs={"rows": 1, "cols": 20, "style": "width:150px;max-width:150px;box-sizing:border-box"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.fields:
            return
        for name in ("product_category", "product_subcategory"):
            self.fields[name] = choice_field(LineItem._meta.get_field(name), OPTIONS[name], getattr(self.instance, name, ""))
            self.fields[name].required = False
        descriptions = {
            "小型回收车": "小型回收车（051 含及以下）",
            "中型回收车": "中型回收车（051 以上至 151 含）",
            "大型回收车": "大型回收车（391）",
        }
        self.fields["product_subcategory"].choices = [
            (value, descriptions.get(value, label))
            for value, label in self.fields["product_subcategory"].choices
        ]
        self.fields["product_category"].widget.attrs["data-product-categories"] = "1"
        self.fields["model"].required = True
        self.fields["line_amount"].required = False
        self.fields["line_amount"].disabled = True
        self.fields["line_amount"].help_text = "数量 × 销售单价(原币)自动计算，不需填写。"

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get("product_category") or ""
        subcategory = cleaned.get("product_subcategory") or ""
        matched = match_model(cleaned.get("model"))
        if matched and (not self.instance.pk or cleaned.get("model") != self.instance.model or not subcategory):
            subcategory = matched
            cleaned["product_subcategory"] = matched
            inferred = category_for(matched, category)
            if inferred:
                category = inferred
                cleaned["product_category"] = inferred
        if category and subcategory and category in CATEGORY_SUBCATEGORIES and subcategory not in CATEGORY_SUBCATEGORIES[category]:
            self.add_error("product_subcategory", "该二级类别不属于所选产品类别。")
        if not category:
            self.add_error("product_category", "请选择产品类别；自营与外购共用的二级类别需手动区分。")
        if not subcategory:
            self.add_error("product_subcategory", "请选择产品类别二级。")
        quantity = cleaned.get("quantity")
        sale_price = cleaned.get("sale_price")
        if quantity is not None and sale_price is not None:
            cleaned["line_amount"] = (quantity * sale_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return cleaned


class MaterialAdminForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = "__all__"
        widgets = {
            "technical_parameters": forms.Textarea(attrs={"rows": 2, "cols": 20, "style": "width:160px;max-width:160px;box-sizing:border-box"}),
            "supply_requirement": forms.Textarea(attrs={"rows": 2, "cols": 20, "style": "width:160px;max-width:160px;box-sizing:border-box"}),
        }

    def clean_position(self):
        return self.cleaned_data["position"] or self.instance.position or 1


class OutboundItemAdminForm(forms.ModelForm):
    class Meta:
        model = OutboundItem
        fields = "__all__"
        widgets = {"notes": forms.Textarea(attrs={"rows": 1, "cols": 20, "style": "width:150px;max-width:150px;box-sizing:border-box"})}

    def clean_position(self):
        return self.cleaned_data["position"] or self.instance.position or 1


class ReceiptAdminForm(forms.ModelForm):
    class Meta:
        model = Receipt
        fields = "__all__"
        widgets = {"notes": forms.Textarea(attrs={"rows": 1, "cols": 20, "style": "width:150px;max-width:150px;box-sizing:border-box"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.fields:
            return
        self.fields["currency"] = choice_field(Receipt._meta.get_field("currency"), OPTIONS["currency"], getattr(self.instance, "currency", ""))
        self.fields["currency"].required = False


class ShipmentAdminForm(forms.ModelForm):
    class Meta:
        model = Shipment
        fields = "__all__"
        widgets = {"notes": forms.Textarea(attrs={"rows": 1, "cols": 20, "style": "width:150px;max-width:150px;box-sizing:border-box"})}
