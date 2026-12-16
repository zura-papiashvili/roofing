"""Explicitly bounded, validated MCP mutations. No arbitrary SQL or deletion."""
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.dateparse import parse_date
from store.models import CatalogueCategory, CatalogueProduct, CraftsmanSurvey, QuoteRequest, WorkshopVisit, McpWriteAudit
from store.survey_import import import_survey_drafts

ID={"type":"integer","minimum":1,"maximum":2147483647}
STR=lambda n:{"type":"string","maxLength":n}
BOOL={"type":"boolean"}
MONEY={"type":["string","null"],"description":"GEL decimal string, e.g. 12.50; null clears price"}
POSITION={"type":"integer","minimum":0,"maximum":100000}
CATEGORY_FIELDS={"slug":STR(50),"name_ka":STR(160),"name_en":STR(160),"name_ru":STR(160),"active":BOOL,"position":POSITION}
PRODUCT_FIELDS={"category_id":ID,"slug":STR(50),"name_ka":STR(160),"name_en":STR(160),"name_ru":STR(160),"description_ka":STR(6000),"description_en":STR(6000),"description_ru":STR(6000),"price":MONEY,"price_per_meter":MONEY,"price_per_piece":MONEY,"material":STR(160),"dimensions":STR(160),"thickness":STR(100),"colors":STR(160),"image_url":STR(500),"profile":{"type":"string","enum":["","flat","l","u","z","ridge"]},"dimension_limits":{"type":"object","description":"Each applicable dimension key maps to [min,max] in mm."},"featured":BOOL,"position":POSITION}
QUOTE_FIELDS={"status":{"type":"string","enum":["new","contacted","quoted","accepted","closed"]},"quoted_price":MONEY,"staff_note":STR(4000),"follow_up":{"type":["string","null"],"description":"YYYY-MM-DD or null"}}
SPECS=[
    ("create_category","Create a catalogue category with confirmed names.",CATEGORY_FIELDS,["slug","name_ka","name_en","name_ru"]),
    ("update_category","Edit category fields; do not change active status without user approval.",{"category_id":ID,**{k:v for k,v in CATEGORY_FIELDS.items() if k!="slug"}},["category_id"]),
    ("create_product","Create unpublished product draft. Never invent specifications or prices.",PRODUCT_FIELDS,["category_id","slug","name_ka","name_en","name_ru"]),
    ("update_product","Edit product fields and confirmed prices; publication is a separate operation.",{"product_id":ID,**{k:v for k,v in PRODUCT_FIELDS.items() if k!="slug"}},["product_id"]),
    ("set_product_publication","Publish or unpublish one product only after explicit user approval.",{"product_id":ID,"published":BOOL},["product_id","published"]),
    ("import_survey_products","Create unpublished drafts from submitted questionnaire, without overwriting existing products. Copy exact submitted unit prices when valid.",{"survey_id":ID},["survey_id"]),
    ("update_quote","Update quote status, price, internal note or next contact date.",{"quote_id":ID,**QUOTE_FIELDS},["quote_id"]),
    ("record_workshop_visit","Record one actual in-person visit and whether an order was placed.",{"source":{"type":"string","enum":["google","facebook","referral","passing","returning","other","unknown"]},"ordered":BOOL},["source","ordered"]),
]
WRITE_NAMES={s[0] for s in SPECS}

def validate_value(key,value,spec):
    kind=spec["type"]
    if kind=="integer":
        if type(value) is not int or not spec["minimum"]<=value<=spec["maximum"]: raise ValueError("Invalid "+key)
    elif kind=="boolean":
        if type(value) is not bool: raise ValueError("Invalid "+key)
    elif kind=="string":
        if not isinstance(value,str) or len(value)>spec.get("maxLength",500) or ("enum" in spec and value not in spec["enum"]): raise ValueError("Invalid "+key)
    elif kind=="object":
        if not isinstance(value,dict): raise ValueError("Invalid "+key)
    elif isinstance(kind,list):
        if value is not None and (not isinstance(value,str) or len(value)>32): raise ValueError("Invalid "+key)
    if key in ("price","price_per_meter","price_per_piece","quoted_price") and value is not None:
        try:
            value=Decimal(value)
            if not value.is_finite() or value<0 or value.as_tuple().exponent < -2: raise ValueError("Invalid price")
        except (InvalidOperation,TypeError): raise ValueError("Invalid price")
    if key=="follow_up" and value is not None:
        value=parse_date(value)
        if value is None: raise ValueError("Invalid follow-up date")
    return value

def get_locked(model,pk):
    obj=model.objects.select_for_update().filter(pk=pk).first()
    if obj is None: raise ValueError("Record not found")
    return obj

def save(obj,fields):
    for key,value in fields.items(): setattr(obj,key,value)
    exclude = []
    if isinstance(obj,CatalogueProduct) and not obj.published:
        exclude = [key for key in ("description_ka","description_en","description_ru") if not getattr(obj,key)]
    obj.full_clean(exclude=exclude)
    obj.save()
    return obj

@transaction.atomic
def invoke_write(name,args,grant):
    from store.models import McpGrant
    grant=McpGrant.objects.select_for_update().filter(pk=grant.pk,revoked=False,user__is_active=True,user__is_superuser=True,user__is_staff=True).first()
    if not grant or "mcp:write" not in grant.scopes.split(): raise ValueError("Write access required")
    _,_,schema,required=next(s for s in SPECS if s[0]==name)
    if not isinstance(args,dict) or set(args)-set(schema) or not set(required)<=set(args): raise ValueError("Invalid fields")
    data={k:validate_value(k,v,schema[k]) for k,v in args.items()}
    if name=="create_category":
        obj=save(CatalogueCategory(),data)
    elif name=="update_category":
        obj=save(get_locked(CatalogueCategory,data.pop("category_id")),data)
    elif name=="create_product":
        obj=save(CatalogueProduct(published=False),data)
    elif name=="update_product":
        obj=save(get_locked(CatalogueProduct,data.pop("product_id")),data)
    elif name=="set_product_publication":
        obj=get_locked(CatalogueProduct,data.pop("product_id"))
        if data["published"] and not obj.category.active: raise ValueError("Category is inactive")
        obj=save(obj,data)
    elif name=="import_survey_products":
        survey=get_locked(CraftsmanSurvey,data["survey_id"])
        if not survey.submitted_at: raise ValueError("Survey is not submitted")
        created,skipped=import_survey_drafts(survey,copy_prices=True)
        McpWriteAudit.objects.create(grant=grant,tool=name,target=str(survey.pk))
        return {"created":created,"skipped":skipped,"published":False}
    elif name=="update_quote":
        obj=save(get_locked(QuoteRequest,data.pop("quote_id")),data)
    else:
        obj=save(WorkshopVisit(),data)
    McpWriteAudit.objects.create(grant=grant,tool=name,target=str(obj.pk))
    return {"id":obj.pk,"success":True}
