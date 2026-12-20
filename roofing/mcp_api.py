"""Stateless, authenticated Streamable HTTP MCP transport."""
import json
from decimal import Decimal
from store.sheets import CATALOGUE, parse_selection, fabrication_rate
from datetime import timedelta
from django.db import DatabaseError
from django.core.exceptions import ValidationError
from django.db.models import Count, Sum, Q
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from store.models import CraftsmanSurvey, CatalogueProduct, DailyPublicEvent, WorkshopVisit, CatalogueCategory, QuoteRequest, Customer, Prospect
from .craftsman_survey import draft_summary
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
    tool("calculate_price","Calculate a linear flashing estimate using the website material catalogue. Dimensions in mm; company discount applies only to material.",{"sheet":{"type":"string"},"profile":{"type":"string","enum":["ridge","l","u","z","flat"]},"a":{"type":"integer","minimum":1,"maximum":1250},"b":{"type":"integer","minimum":1,"maximum":1250},"c":{"type":"integer","minimum":1,"maximum":1250},"length":{"type":"integer","minimum":200,"maximum":15000},"quantity":{"type":"integer","minimum":1,"maximum":100000},"customer_type":{"type":"string","enum":["private","company"]}},["sheet","profile","a","length","quantity","customer_type"]),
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
TOOLS += [tool(name,description,props,required,write=True) for name,description,props,required in SPECS]
def integer(args,key,default,min_value,max_value):
    value=args.get(key,default)
    if type(value) is not int or not min_value<=value<=max_value:
        raise ValueError("Invalid "+key)
    return value

def invoke(name,args):
    schemas={t["name"]:t["inputSchema"] for t in TOOLS}
    if name not in schemas or not isinstance(args,dict) or set(args)-set(schemas[name]["properties"]):
        raise ValueError("Unknown tool or arguments")
    if name=="list_materials":
        return {"currency":"GEL","fabrication_per_m":Decimal(fabrication_rate())/100,"materials":[{"id":key,**{k:v for k,v in row.items() if k not in ("rate","hex")},"retail_per_m2":Decimal(row["rate"])/100,"company_per_m2":Decimal(row["rate"])*Decimal("0.009")} for key,row in CATALOGUE.items()]}
    if name=="calculate_price":
        customer=args.get("customer_type")
        if customer not in ("private","company") or not isinstance(args.get("sheet"),str) or not isinstance(args.get("profile"),str):
            raise ValueError("Invalid selection")
        params={k:str(v) for k,v in args.items() if k!="customer_type"}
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
        return {"currency":"GEL","customer_type":customer,"sheet":args["sheet"],"quantity":selection.quantity,"area_m2":Decimal(selection.width*selection.dimensions["length"]*selection.quantity)/1000000,"fabrication_per_m":Decimal(fabrication_rate())/100,"material_purchase_estimate":discounted["material"],"material_margin_before_other_costs":result["material"]-discounted["material"],**result}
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
            "capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"limona","version":"1.2.0"}}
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
            if name in WRITE_NAMES:
                if "mcp:write" not in grant.scopes.split():
                    return reply({"error":"insufficient_scope"},403)
                data=invoke_write(name,args,grant)
            else:
                data=invoke(name,args)
            from django.core.serializers.json import DjangoJSONEncoder
            result={"content":[{"type":"text","text":json.dumps(data,cls=DjangoJSONEncoder,ensure_ascii=False)}]}
        except (ValueError,TypeError,ValidationError):
            result={"isError":True,"content":[{"type":"text","text":"Invalid tool or arguments; record may not exist."}]}
        except DatabaseError:
            result={"isError":True,"content":[{"type":"text","text":"Database temporarily unavailable."}]}
    else:
        return rpc_error(id,-32601,"Method not found")
    return reply({"jsonrpc":"2.0","id":id,"result":result})
