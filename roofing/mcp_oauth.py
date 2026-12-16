"""Restricted OAuth 2.1 authorization for LIMONA's read-only MCP."""
import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.http import JsonResponse, HttpResponseRedirect, HttpResponseForbidden
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from store.models import McpGrant

SCOPE = "mcp:read"
WRITE_SCOPE = "mcp:write"
SCOPES = (SCOPE, WRITE_SCOPE)

def valid_scope(value):
    return isinstance(value,str) and set(value.split()) <= set(SCOPES)
CALLBACK = re.compile(r"https://chatgpt\.com/(?:connector_platform_oauth_redirect|connector/oauth/[A-Za-z0-9_-]{1,200})\Z")
PKCE = re.compile(r"[A-Za-z0-9_-]{43}\Z")
VERIFIER = re.compile(r"[A-Za-z0-9._~-]{43,128}\Z")
CLIENT_SALT = "limona-mcp-client-v1"

def origin():
    return settings.PUBLIC_ORIGIN

def resource():
    return origin() + "/mcp"

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def reply(data, status=200):
    response = JsonResponse(data, status=status)
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Referrer-Policy"] = "no-referrer"
    return response

def error(code, status=400):
    return reply({"error":code}, status)

def enabled():
    return not settings.LIMONA_DEV_MODE

def client_secret(client_id):
    return salted_hmac("limona-mcp-client-secret", client_id, algorithm="sha256").hexdigest()

def read_client(client_id):
    if not isinstance(client_id,str) or len(client_id)>2000:
        return None
    try:
        data = signing.loads(client_id, salt=CLIENT_SALT)
        if not CALLBACK.fullmatch(data["redirect"]) or data["method"] not in ("none","client_secret_post","client_secret_basic"):
            return None
        return data
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None

@require_GET
def protected_resource(request):
    return reply({"resource":resource(),"authorization_servers":[origin()],
                  "scopes_supported":list(SCOPES),"bearer_methods_supported":["header"],"resource_name":"LIMONA"})

@require_GET
def metadata(request):
    return reply({"issuer":origin(),"authorization_endpoint":origin()+"/mcp/authorize",
        "token_endpoint":origin()+"/mcp/token","registration_endpoint":origin()+"/mcp/register",
        "response_types_supported":["code"],"grant_types_supported":["authorization_code","refresh_token"],
        "token_endpoint_auth_methods_supported":["none","client_secret_post","client_secret_basic"],
        "code_challenge_methods_supported":["S256"],"scopes_supported":list(SCOPES),
        "authorization_response_iss_parameter_supported":True})

@csrf_exempt
@require_POST
def register(request):
    if not enabled():
        return error("temporarily_unavailable",503)
    if len(request.body)>12000:
        return error("invalid_client_metadata")
    try:
        data=json.loads(request.body)
        redirects=data["redirect_uris"]
        method=data.get("token_endpoint_auth_method","client_secret_basic")
        if not isinstance(redirects,list) or len(redirects)!=1 or not isinstance(redirects[0],str) or not CALLBACK.fullmatch(redirects[0]):
            return error("invalid_redirect_uri")
        if method not in ("none","client_secret_post","client_secret_basic"):
            return error("invalid_client_metadata")
        if not valid_scope(data.get("scope",SCOPE)):
            return error("invalid_scope")
    except (ValueError,TypeError,KeyError,AttributeError):
        return error("invalid_client_metadata")
    client_id=signing.dumps({"redirect":redirects[0],"method":method,"nonce":secrets.token_urlsafe(18)},salt=CLIENT_SALT)
    result={"client_id":client_id,"redirect_uris":redirects,"token_endpoint_auth_method":method,
        "grant_types":["authorization_code","refresh_token"],"response_types":["code"],"scope":" ".join(SCOPES)}
    if method!="none":
        result.update(client_secret=client_secret(client_id),client_secret_expires_at=0)
    return reply(result,201)

def callback(fields, **extra):
    query={"state":fields["state"],"iss":origin(),**extra}
    response=HttpResponseRedirect(fields["redirect_uri"]+"?"+urlencode(query))
    response["Cache-Control"]="no-store"
    response["Referrer-Policy"]="no-referrer"
    return response

@never_cache
@require_http_methods(["GET","POST"])
def authorize(request):
    if not enabled():
        return error("temporarily_unavailable",503)
    data=request.POST if request.method=="POST" else request.GET
    fields={k:data.get(k,"") for k in ("client_id","redirect_uri","response_type","scope","state","code_challenge","code_challenge_method","resource")}
    client=read_client(fields["client_id"])
    if not client or fields["redirect_uri"]!=client["redirect"]:
        return error("invalid_client")
    if (fields["response_type"]!="code" or not valid_scope(fields["scope"]) or not 1<=len(fields["state"])<=2000
        or fields["code_challenge_method"]!="S256" or not PKCE.fullmatch(fields["code_challenge"])
        or fields["resource"] not in ("",resource())):
        return error("invalid_request")
    if not request.user.is_authenticated:
        if request.method!="GET":
            return error("login_required",401)
        return HttpResponseRedirect(reverse("limona_admin:login")+"?"+urlencode({"next":request.get_full_path()}))
    if not (request.user.is_active and request.user.is_superuser and request.user.is_staff):
        return HttpResponseForbidden("Only LIMONA owner administrators can authorize MCP.")
    if request.method=="GET":
        response=render(request,"admin/mcp_consent.html",{"fields":fields})
        response["X-Robots-Tag"]="noindex, nofollow"
        # no-referrer makes browser form POST Origin null, rejected by Django CSRF.
        # same-origin preserves the origin for the local form, not external sites.
        response["Referrer-Policy"]="same-origin"
        response["X-Frame-Options"]="DENY"
        return response
    if data.get("decision")!="allow":
        return callback(fields,error="access_denied")
    code=secrets.token_urlsafe(32)
    granted = " ".join(SCOPES) if data.get("write_access")=="on" else SCOPE
    if WRITE_SCOPE in fields["scope"].split() and WRITE_SCOPE not in granted:
        return callback(fields,error="access_denied")
    McpGrant.objects.create(user=request.user,scopes=granted,client_digest=digest(fields["client_id"]),
        redirect_uri=fields["redirect_uri"],challenge=fields["code_challenge"],
        code_digest=digest(code),code_expires=timezone.now()+timedelta(minutes=5))
    return callback(fields,code=code)

def credentials(request):
    client_id=request.POST.get("client_id","")
    secret=request.POST.get("client_secret","")
    header=request.headers.get("Authorization","")
    if header:
        if not header.startswith("Basic ") or len(header)>6000:
            return None
        try:
            from urllib.parse import unquote_plus
            parts=base64.b64decode(header[6:],validate=True).decode().split(":",1)
            if len(parts)!=2 or client_id or secret:
                return None
            client_id,secret=map(unquote_plus,parts)
        except (ValueError,UnicodeError):
            return None
    client=read_client(client_id)
    if not client:
        return None
    method=client["method"]
    if method=="none":
        if secret or header:
            return None
    elif (method=="client_secret_basic")!=bool(header) or not re.fullmatch(r"[0-9a-f]{64}",secret) or not hmac.compare_digest(secret,client_secret(client_id)):
        return None
    return client_id

@csrf_exempt
@require_POST
def token(request):
    if not enabled():
        return error("temporarily_unavailable",503)
    if request.content_type!="application/x-www-form-urlencoded" or len(request.body)>16000:
        return error("invalid_request")
    client_id=credentials(request)
    if not client_id:
        return error("invalid_client",401)
    if request.POST.get("resource","") not in ("",resource()) or not valid_scope(request.POST.get("scope","")):
        return error("invalid_target")
    now=timezone.now()
    with transaction.atomic():
        qs=McpGrant.objects.select_for_update().filter(client_digest=digest(client_id),revoked=False,
            user__is_active=True,user__is_staff=True,user__is_superuser=True)
        kind=request.POST.get("grant_type")
        if kind=="authorization_code":
            code=request.POST.get("code","")
            verifier=request.POST.get("code_verifier","")
            if not 1<=len(code)<=128 or not VERIFIER.fullmatch(verifier):
                return error("invalid_grant")
            grant=qs.filter(code_digest=digest(code),code_used=False,code_expires__gt=now).first()
            if not grant or request.POST.get("redirect_uri")!=grant.redirect_uri:
                return error("invalid_grant")
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            if not hmac.compare_digest(challenge,grant.challenge):
                return error("invalid_grant")
            grant.code_used=True
        elif kind=="refresh_token":
            refresh=request.POST.get("refresh_token","")
            if not 1<=len(refresh)<=128:
                return error("invalid_grant")
            grant=qs.filter(refresh_digest=digest(refresh),refresh_expires__gt=now,code_used=True).first()
            if not grant:
                return error("invalid_grant")
        else:
            return error("unsupported_grant_type")
        requested=set(request.POST.get("scope","").split())
        if requested and not requested <= set(grant.scopes.split()):
            return error("invalid_scope")
        if requested and WRITE_SCOPE not in requested:
            grant.scopes=SCOPE
        access=secrets.token_urlsafe(32)
        refresh=secrets.token_urlsafe(32)
        grant.access_digest=digest(access)
        grant.access_expires=now+timedelta(hours=1)
        grant.refresh_digest=digest(refresh)
        if kind=="authorization_code":
            grant.refresh_expires=now+timedelta(days=30)
        grant.save(update_fields=["code_used","access_digest","access_expires","refresh_digest","refresh_expires","scopes"])
    return reply({"access_token":access,"token_type":"Bearer","expires_in":3600,"refresh_token":refresh,"scope":grant.scopes})

def authenticated(request):
    if not enabled():
        return False
    value=request.headers.get("Authorization","")
    if not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}",value,re.IGNORECASE):
        return False
    return McpGrant.objects.filter(access_digest=digest(value.split(" ",1)[1]),revoked=False,
        code_used=True,access_expires__gt=timezone.now(),user__is_active=True,user__is_staff=True,user__is_superuser=True).first()
