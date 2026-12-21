"""Stateless, authenticated Streamable HTTP MCP transport."""
import json
from decimal import Decimal
from store.sheets import stock_lengths, CATALOGUE, parse_selection, fabrication_rate
from datetime import timedelta
from django.db import DatabaseError, transaction
from django.core.exceptions import ValidationError
from django.db.models import Count, Sum, Q
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from store.models import CraftsmanSurvey, CatalogueProduct, DailyPublicEvent, WorkshopVisit, CatalogueCategory, QuoteRequest, Customer, Prospect, McpWriteAudit, McpGrant
from .craftsman_survey import draft_summary
from .offers import offer_links
from .offer_pricing import offer_line
from .mcp_oauth import authenticated, origin, reply
from .mcp_write import SPECS, WRITE_NAMES, invoke_write, PROSPECT_FIELDS, ID

VERSIONS=("2025-03-26","2025-06-18","2025-11-25")
def tool(name, description, properties=None, required=None, write=False):
    return {"name":name,"description":description,"inputSchema":{"type":"object","properties":properties or {},
        "required":required or [],"additionalProperties":False},
        "annotations":{"readOnlyHint":not write,"destructiveHint":write,"idempotentHint":not write,"openWorldHint":False},
        "securitySchemes":[{"type":"oauth2","scopes":["mcp:read","mcp:write"] if write else ["mcp:read"]}]}

TOOLS=[
    tool("list_materials","List calculator material IDs, origin, thickness, RAL and retail and company prices in GEL per square metre."),
    tool("calculate_price","Calculate a linear flashing estimate using the website material catalogue. Pass product_slug for standard lengths: pipe 4000/6000/8000 mm, other linear products 3000 mm. Company discount applies only to material.",{"product_slug":{"type":"string","enum":["pipe","ridge","valley","verge","eaves","parapet","window-sill","gutter"]},"sheet":{"type":"string"},"profile":{"type":"string","enum":["ridge","l","u","z","flat"]},"a":{"type":"integer","minimum":1,"maximum":1250},"b":{"type":"integer","minimum":1,"maximum":1250},"c":{"type":"integer","minimum":1,"maximum":1250},"length":{"type":"integer","minimum":200,"maximum":15000},"quantity":{"type":"integer","minimum":1,"maximum":100000},"coverage_mm":{"type":"integer","minimum":1,"maximum":100000000},"overlap_mm":{"type":"integer","minimum":0,"maximum":500},"customer_type":{"type":"string","enum":["private","company"]}},["sheet","profile","a","length","customer_type"]),
    tool("list_craftsman_surveys","List private LIMONA craftsman questionnaires and submission progress."),
    tool("get_craftsman_survey","Read exact submitted answers (or draft if unfinished), including meter and piece prices in GEL. Never treat drafts as confirmed.",{"survey_id":{"type":"integer","minimum":1}},["survey_id"]),
    tool("list_products","List catalogue products, publication status, prices and specifications; includes unpublished drafts.",{"offset":{"type":"integer","minimum":0,"maximum":100000},"limit":{"type":"integer","minimum":1,"maximum":100}}),
    tool("get_analytics","Aggregate public page and interaction counts. Counts are not unique visitors.",{"days":{"type":"integer","minimum":1,"maximum":90}}),
    tool("get_workshop_visits","Aggregate manually recorded workshop visits and orders by reported source.",{"days":{"type":"integer","minimum":1,"maximum":90}}),
    tool("list_categories","List catalogue categories.",{"limit":{"type":"integer","minimum":1,"maximum":100}}),
    tool("list_quotes","List private customer requests and status, newest first.",{"limit":{"type":"integer","minimum":1,"maximum":100},"status":{"type":"string","enum":["new","contacted","quoted","accepted","closed"]}}),
    tool("list_customers","List CRM customers with their contact data.",{"limit":{"type":"integer","minimum":1,"maximum":100}}),
    tool("list_prospects","Search private potential clients and construction projects, filter by source, priority, status or stage, newest first.",{"offset":{"type":"integer","minimum":0,"maximum":100000},"limit":{"type":"integer","minimum":1,"maximum":100},"query":{"type":"string","maxLength":250},**{key:PROSPECT_FIELDS[key] for key in ("source","priority","status","stage","category")}}),
    tool("get_prospect","Read one private potential client, including contact and source data.",{"prospect_id":ID},["prospect_id"]),
]
OFFER_FIELDS={"customer_name":{"type":"string","maxLength":100},"phone":{"type":"string","maxLength":32},"customer_type":{"type":"string","enum":["private","company"]},"items":{"type":"array","minItems":1,"maxItems":100,"items":{"type":"object","properties":{**{k:v for k,v in TOOLS[1]["inputSchema"]["properties"].items() if k!="customer_type"},"name":{"type":"string","maxLength":160},"section":{"type":"string","maxLength":100},"product_id":ID},"required":["name"],"additionalProperties":False}}}
OFFER_WRITES={"create_offer","update_offer"}
TOOLS += [
    tool("create_offer","Save an unsent offer draft. Mix calculated sheet items with finished accessories using product_id and quantity. Legacy clients may select finished products with sheet=product:ID; their required dimension placeholders are ignored.",OFFER_FIELDS,list(OFFER_FIELDS),write=True),
    tool("update_offer","Replace an unsent offer draft with recalculated items.",{"offer_id":ID,**OFFER_FIELDS},["offer_id",*OFFER_FIELDS],write=True),
    tool("get_offer","Read a saved internal offer.",{"offer_id":ID},["offer_id"]),
    tool("list_offers","List internal offer drafts.",{"limit":{"type":"integer","minimum":1,"maximum":100}}),
]
TOOLS += [tool(name,description,props,required,write=True) for name,description,props,required in SPECS]
def integer(args,key,default,min_value,max_value):
    value=args.get(key,default)
    if type(value) is not int or not min_value<=value<=max_value:
        raise ValueError("Invalid "+key)
    return value

def offer_data(obj):
    return {"offer_id":obj.pk,"number":f"LIM-{obj.pk:06d}","customer_name":obj.customer_name,"phone":obj.phone,"status":obj.status,"created_at":obj.created_at,"total":obj.quoted_price,**obj.configuration,**offer_links(obj)}

@transaction.atomic
def save_offer(name,args,grant):
    grant=McpGrant.objects.select_for_update().filter(pk=grant.pk,revoked=False,user__is_active=True,user__is_superuser=True,user__is_staff=True).first()
    if not grant or "mcp:write" not in grant.scopes.split():
        raise ValueError("Write access required")
    required=set(OFFER_FIELDS)|({"offer_id"} if name=="update_offer" else set())
    if not isinstance(args,dict) or set(args)!=required:
        raise ValueError("Invalid fields")
    for key,n in (("customer_name",100),("phone",32)):
        if not isinstance(args[key],str) or (key=="customer_name" and not args[key].strip()) or len(args[key])>n:
            raise ValueError(key)
    if args["customer_type"] not in ("private","company"):
        raise ValueError("Invalid customer type")
    items=args["items"]
    if not isinstance(items,list) or not 1<=len(items)<=100:
        raise ValueError("items")
    lines=[offer_line(item,args["customer_type"],invoke) for item in items]
    total=sum(line["estimate"]["total"] for line in lines)
    from django.core.serializers.json import DjangoJSONEncoder
    config=json.loads(json.dumps({"kind":"mcp_offer","customer_type":args["customer_type"],"items":lines,"currency":"GEL"},cls=DjangoJSONEncoder))
    obj=QuoteRequest(locale="ka",status="new") if name=="create_offer" else QuoteRequest.objects.select_for_update().filter(pk=integer(args,"offer_id",None,1,2147483647),configuration__kind="mcp_offer",status="new",telegram_sent_at__isnull=True).first()
    if obj is None:
        raise ValueError("Draft not found")
    obj.customer_name=args["customer_name"].strip()
    obj.phone=args["phone"].strip()
    obj.product_name="კომერციული შეთავაზება"
    obj.quantity=sum(line["estimate"]["quantity"] for line in lines)
    obj.configuration=config
    obj.quoted_price=total
    obj.full_clean(exclude=["phone"] if not obj.phone else None)
    obj.save()
    McpWriteAudit.objects.create(grant=grant,tool=name,target=str(obj.pk))
    return offer_data(obj)

from . import search_console

for spec in search_console.SPECS:
    search_tool = tool(*spec)
    search_tool["annotations"]["openWorldHint"] = True
    TOOLS.append(search_tool)


def invoke(name,args):
    schemas={t["name"]:t["inputSchema"] for t in TOOLS}
    if name not in schemas or not isinstance(args,dict) or set(args)-set(schemas[name]["properties"]):
        raise ValueError("Unknown tool or arguments")
    if name in {spec[0] for spec in search_console.SPECS}:
        return search_console.run(name, args)
    if name=="get_offer":
        obj=QuoteRequest.objects.filter(pk=integer(args,"offer_id",None,1,2147483647),configuration__kind="mcp_offer").first()
        if obj is None:
            raise ValueError("Offer not found")
        return offer_data(obj)
    if name=="list_offers":
        return {"offers":[offer_data(obj) for obj in QuoteRequest.objects.filter(configuration__kind="mcp_offer")[:integer(args,"limit",20,1,100)]]}
    if name=="list_materials":
        return {"currency":"GEL","fabrication_per_m":Decimal(fabrication_rate())/100,"materials":[{"id":key,**{k:v for k,v in row.items() if k not in ("rate","hex")},"retail_per_m2":Decimal(row["rate"])/100,"company_per_m2":Decimal(row["rate"])*Decimal("0.009")} for key,row in CATALOGUE.items()]}
    if name=="calculate_price":
        customer=args.get("customer_type")
        if customer not in ("private","company") or not isinstance(args.get("sheet"),str) or not isinstance(args.get("profile"),str):
            raise ValueError("Invalid selection")
        params={k:str(v) for k,v in args.items() if k not in ("customer_type","coverage_mm","overlap_mm")}
        coverage=args.get("coverage_mm")
        overlap=integer(args,"overlap_mm",100,0,500)
        length=integer(args,"length",None,200,15000)
        slug=args.get("product_slug")
        if slug is not None and (not isinstance(slug,str) or length not in stock_lengths(slug)):
            raise ValueError("Invalid standard length for product")
        if overlap>=length:
            raise ValueError("Overlap must be shorter than part")
        if coverage is not None:
            coverage=integer(args,"coverage_mm",None,1,100000000)
            if "quantity" in args:
                raise ValueError("Specify quantity or coverage, not both")
            params["quantity"]=str(max(1,(coverage-overlap+length-overlap-1)//(length-overlap)))
        elif "quantity" not in args:
            raise ValueError("Quantity or coverage required")
        for k in ("a","b","c","length","quantity"):
            if k in args and type(args[k]) is not int:
                raise ValueError("Invalid dimension")
        selection=parse_selection(params)
        if not selection.profile:
            raise ValueError("Invalid profile")
        from dataclasses import replace
        retail=selection.estimate()
        discounted=replace(selection,sheet={**selection.sheet,"rate":Decimal(selection.sheet["rate"])*Decimal("0.9")}).estimate()
        result=discounted if customer=="company" else retail
        return {"stock_lengths_mm":list(stock_lengths(slug)),"currency":"GEL","customer_type":customer,"sheet":args["sheet"],"quantity":selection.quantity,"overlap_mm":overlap,"effective_coverage_mm":length*selection.quantity-overlap*(selection.quantity-1),"area_m2":Decimal(selection.width*selection.dimensions["length"]*selection.quantity)/1000000,"fabrication_per_m":Decimal(fabrication_rate())/100,"material_purchase_estimate":discounted["material"],"material_margin_before_other_costs":result["material"]-discounted["material"],**result}
    if name=="list_craftsman_surveys":
        return {"surveys":list(CraftsmanSurvey.objects.order_by("-created_at").values("id","label","active","created_at","draft_saved_at","submitted_at")[:100])}
    if name=="get_craftsman_survey":
        pk=integer(args,"survey_id",None,1,2147483647)
        s=CraftsmanSurvey.objects.filter(pk=pk).first()
        if not s:
            raise ValueError("Survey not found")
        return {"id":s.pk,"label":s.label,"submitted_at":s.submitted_at,"draft_saved_at":s.draft_saved_at,
            "status":"submitted" if s.submitted_at else "draft" if s.draft_saved_at else "not_started",
            "answers":s.answers if s.submitted_at else draft_summary(s.draft.get("values",{}))}
    if name=="list_products":
        offset=integer(args,"offset",0,0,100000)
        limit=integer(args,"limit",50,1,100)
        qs=CatalogueProduct.objects.order_by("position","id")
        return {"total":qs.count(),"offset":offset,"products":list(qs.values("id","slug","name_ka","name_en","name_ru","category__name_ka","published","price","price_per_meter","price_per_piece","material","dimensions","thickness","colors","profile","dimension_limits")[offset:offset+limit])}
    if name=="list_categories":
        limit=integer(args,"limit",50,1,100)
        return {"categories":list(CatalogueCategory.objects.values("id","slug","name_ka","name_ru","name_en","active","position")[:limit])}
    if name=="list_quotes":
        limit=integer(args,"limit",50,1,100)
        qs=QuoteRequest.objects.all()
        if "status" in args:
            if args["status"] not in QuoteRequest.Status.values:
                raise ValueError("Invalid status")
            qs=qs.filter(status=args["status"])
        return {"quotes":list(qs.values("id","customer_id","customer_name","phone","product_name","dimensions","quantity","details","status","quoted_price","follow_up","staff_note","created_at")[:limit])}
    if name=="list_customers":
        limit=integer(args,"limit",50,1,100)
        return {"customers":list(Customer.objects.values("id","name","phone","created_at")[:limit])}
    if name=="get_prospect":
        pk=integer(args,"prospect_id",None,1,2147483647)
        obj=Prospect.objects.filter(pk=pk).values().first()
        if obj is None:
            raise ValueError("Prospect not found")
        return obj
    if name=="list_prospects":
        limit=integer(args,"limit",50,1,100)
        offset=integer(args,"offset",0,0,100000)
        qs=Prospect.objects.all()
        for key in ("source","priority","status","stage","category"):
            if key in args:
                if args[key] not in PROSPECT_FIELDS[key]["enum"]:
                    raise ValueError("Invalid "+key)
                qs=qs.filter(**{key:args[key]})
        query=args.get("query","")
        if not isinstance(query,str) or len(query)>250:
            raise ValueError("Invalid query")
        if query.strip():
            query=query.strip()
            qs=qs.filter(Q(company__icontains=query)|Q(project__icontains=query)|Q(source_reference__icontains=query)|Q(location__icontains=query)|Q(phone__icontains=query)|Q(email__icontains=query))
        return {"total":qs.count(),"offset":offset,"prospects":list(qs.values()[offset:offset+limit])}
    days=integer(args,"days",30,1,90)
    today=timezone.localdate()
    start=today-timedelta(days=days-1)
    if name=="get_analytics":
        rows=DailyPublicEvent.objects.filter(day__range=(start,today)).order_by("event").values("event").annotate(count=Sum("count"))
        return {"from":start,"to":today,"events":list(rows)}
    rows=WorkshopVisit.objects.filter(created_at__date__range=(start,today)).order_by("source","ordered").values("source","ordered").annotate(count=Count("id"))
    return {"from":start,"to":today,"visits":list(rows)}

def rpc_error(id,code,message,status=200):
    return reply({"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message}},status)

@csrf_exempt
def mcp(request):
    if request.headers.get("Origin") not in (None,origin(),"https://chatgpt.com"):
        return reply({"error":"forbidden_origin"},403)
    grant=authenticated(request)
    if not grant:
        response=reply({"error":"unauthorized"},401)
        response["WWW-Authenticate"]='Bearer resource_metadata="'+origin()+'/.well-known/oauth-protected-resource/mcp", scope="mcp:read mcp:write"'
        return response
    if request.method!="POST":
        return HttpResponse(status=405,headers={"Allow":"POST","Cache-Control":"no-store","X-Robots-Tag":"noindex, nofollow"})
    if request.content_type!="application/json" or len(request.body)>64000:
        return rpc_error(None,-32600,"Invalid request",400)
    if request.headers.get("MCP-Protocol-Version") not in (None,*VERSIONS):
        return rpc_error(None,-32600,"Unsupported protocol version",400)
    try:
        msg=json.loads(request.body)
    except ValueError:
        return rpc_error(None,-32700,"Parse error",400)
    if not isinstance(msg,dict) or msg.get("jsonrpc")!="2.0" or not isinstance(msg.get("method"),str):
        return rpc_error(None,-32600,"Invalid request",400)
    method=msg["method"]
    id=msg.get("id")
    params=msg.get("params",{})
    if not isinstance(params,dict) or (id is not None and type(id) not in (str,int)):
        return rpc_error(None,-32602,"Invalid params",400)
    if "id" not in msg:
        return HttpResponse(status=202,headers={"Cache-Control":"no-store","X-Robots-Tag":"noindex, nofollow"})
    if method=="initialize":
        version=params.get("protocolVersion")
        result={"protocolVersion":version if version in VERSIONS else VERSIONS[-1],
            "capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"limona","version":"1.5.0"}}
    elif method=="ping":
        result={}
    elif method=="tools/list":
        result={"tools":TOOLS}
    elif method=="tools/call":
        try:
            name=params.get("name")
            args=params.get("arguments",{})
            if not isinstance(name,str):
                raise ValueError("Invalid tool")
            if name in OFFER_WRITES:
                data=save_offer(name,args,grant)
            elif name in WRITE_NAMES:
                if "mcp:write" not in grant.scopes.split():
                    return reply({"error":"insufficient_scope"},403)
                data=invoke_write(name,args,grant)
            else:
                data=invoke(name,args)
            from django.core.serializers.json import DjangoJSONEncoder
            result={"content":[{"type":"text","text":json.dumps(data,cls=DjangoJSONEncoder,ensure_ascii=False)}]}
        except (ValueError,TypeError,ValidationError):
            result={"isError":True,"content":[{"type":"text","text":"Invalid tool or arguments; record may not exist."}]}
        except search_console.SearchError as exc:
            result={"isError":True,"content":[{"type":"text","text":str(exc)}]}
        except DatabaseError:
            result={"isError":True,"content":[{"type":"text","text":"Database temporarily unavailable."}]}
    else:
        return rpc_error(id,-32601,"Method not found")
    return reply({"jsonrpc":"2.0","id":id,"result":result})


