import base64
import hashlib
import json
from urllib.parse import parse_qs, urlencode, urlsplit
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from store.models import CraftsmanSurvey, McpGrant
from django.utils import timezone

@override_settings(LIMONA_DEV_MODE=False,PUBLIC_ORIGIN="https://limona.ge")
class McpTests(TestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_superuser("owner",password="test-password")
        self.uri="https://chatgpt.com/connector_platform_oauth_redirect"
        self.verifier="v"*43
        self.challenge=base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).decode().rstrip("=")
        self.resource="https://limona.ge/mcp"
    def rpc(self, method, params=None, token=None):
        headers={"HTTP_AUTHORIZATION":"Bearer "+token} if token else {}
        return self.client.post("/mcp",json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params or {}}),content_type="application/json",**headers)
    def register(self,method="none"):
        r=self.client.post("/mcp/register",json.dumps({"redirect_uris":[self.uri],"token_endpoint_auth_method":method}),content_type="application/json")
        self.assertEqual(r.status_code,201)
        return r.json()
    def authorize(self,client_id,write=False):
        fields={"client_id":client_id,"redirect_uri":self.uri,"response_type":"code","state":"test-state","scope":"mcp:read","code_challenge":self.challenge,"code_challenge_method":"S256","resource":self.resource}
        self.assertEqual(self.client.get("/mcp/authorize",fields).status_code,302)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/mcp/authorize",fields),"LIMONA")
        response=self.client.post("/mcp/authorize",{**fields,"decision":"allow",**({"write_access":"on"} if write else {})})
        self.assertEqual(response.status_code,302)
        query=parse_qs(urlsplit(response["Location"]).query)
        self.assertEqual(query["iss"],["https://limona.ge"])
        return query["code"][0]
    def exchange(self,client_id,code,verifier=None,**extra):
        return self.client.post("/mcp/token",urlencode({"grant_type":"authorization_code","client_id":client_id,"code":code,"redirect_uri":self.uri,"code_verifier":verifier or self.verifier,"resource":self.resource,**extra}),content_type="application/x-www-form-urlencoded")
    def test_oauth_and_read_only_tools(self):
        self.assertEqual(self.rpc("tools/list").status_code,401)
        self.assertIn("resource_metadata",self.rpc("tools/list")["WWW-Authenticate"])
        self.assertEqual(self.client.get("/.well-known/oauth-protected-resource/mcp").json()["resource"],self.resource)
        client_id=self.register()["client_id"]
        code=self.authorize(client_id)
        self.assertEqual(self.exchange(client_id,code,"x"*43).status_code,400)
        tokens=self.exchange(client_id,code).json()
        self.assertIn("access_token",tokens)
        access=tokens["access_token"]
        self.assertEqual(self.exchange(client_id,code).status_code,400)
        self.assertEqual(self.rpc("initialize",{"protocolVersion":"2025-06-18"},access).json()["result"]["protocolVersion"],"2025-06-18")
        tools=self.rpc("tools/list",token=access).json()["result"]["tools"]
        self.assertEqual(len(tools),26)
        self.assertEqual(sum(t["annotations"]["readOnlyHint"] for t in tools),14)
        self.assertEqual(self.rpc("tools/call",{"name":"record_workshop_visit","arguments":{"source":"google","ordered":True}},access).status_code,403)
        survey=CraftsmanSurvey.objects.create(label="Test",submitted_at=timezone.now(),answers={"products":[{"name":"Test ridge","meter":"12.50"}]})
        result=self.rpc("tools/call",{"name":"get_craftsman_survey","arguments":{"survey_id":survey.pk}},access).json()["result"]
        self.assertIn("12.50",result["content"][0]["text"])
        self.assertNotIn(str(survey.token),result["content"][0]["text"])
        self.assertTrue(self.rpc("tools/call",{"name":"delete_product","arguments":{}},access).json()["result"]["isError"])
        refresh=self.client.post("/mcp/token",urlencode({"grant_type":"refresh_token","client_id":client_id,"refresh_token":tokens["refresh_token"]}),content_type="application/x-www-form-urlencoded").json()
        self.assertIn("access_token",refresh)
        self.assertEqual(self.rpc("tools/list",token=access).status_code,401)
        self.assertEqual(self.rpc("tools/list",token=refresh["access_token"]).status_code,200)
        McpGrant.objects.update(revoked=True)
        self.assertEqual(self.rpc("tools/list",token=refresh["access_token"]).status_code,401)
    def test_registration_and_csrf(self):
        r=self.client.post("/mcp/register",json.dumps({"redirect_uris":["https://evil.example/"]}),content_type="application/json")
        self.assertEqual(r.status_code,400)
        client_id=self.register()["client_id"]
        csrf=Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post("/mcp/authorize",{"client_id":client_id,"decision":"allow"}).status_code,403)
    def test_nonowner_cannot_authorize(self):
        cid=self.register()["client_id"]
        staff=get_user_model().objects.create_user("staff",is_staff=True)
        self.client.force_login(staff)
        fields={"client_id":cid,"redirect_uri":self.uri,"response_type":"code","state":"s","scope":"mcp:read","code_challenge":self.challenge,"code_challenge_method":"S256","resource":self.resource}
        self.assertEqual(self.client.get("/mcp/authorize",fields).status_code,403)
        self.assertFalse(McpGrant.objects.exists())

    def test_write_consent_and_audit(self):
        from store.models import CatalogueCategory, CatalogueProduct, McpWriteAudit, WorkshopVisit
        cid=self.register()["client_id"]
        access=self.exchange(cid,self.authorize(cid,write=True)).json()["access_token"]
        self.assertIn("mcp:write",McpGrant.objects.get().scopes)
        def call(name, args):
            return self.rpc("tools/call",{"name":name,"arguments":args},access).json()["result"]
        def data(name,args):
            result=call(name,args)
            self.assertFalse(result.get("isError",False),result)
            return json.loads(result["content"][0]["text"])
        cat=data("create_category",{"slug":"test-cat","name_ka":"ტესტი","name_en":"Test","name_ru":"Тест"})["id"]
        product=data("create_product",{"category_id":cat,"slug":"test-part","name_ka":"ტესტი","name_en":"Test","name_ru":"Тест","price_per_meter":"12.50"})["id"]
        self.assertFalse(CatalogueProduct.objects.get(pk=product).published)
        self.assertTrue(call("update_product",{"product_id":product,"price_per_meter":"-1"})["isError"])
        self.assertTrue(call("set_product_publication",{"product_id":product,"published":True})["isError"])
        data("update_product",{"product_id":product,"description_ka":"აღწერა","description_en":"Description","description_ru":"Описание"})
        data("set_product_publication",{"product_id":product,"published":True})
        self.assertTrue(CatalogueProduct.objects.get(pk=product).published)
        survey=CraftsmanSurvey.objects.create(label="Test",submitted_at=timezone.now(),answers={"products":[{"key":"ridge","meter":"15.50","piece":"7.00"}]})
        self.assertEqual(data("import_survey_products",{"survey_id":survey.pk})["created"],1)
        ridge=CatalogueProduct.objects.get(slug="ridge")
        self.assertEqual(str(ridge.price_per_meter),"15.50")
        self.assertFalse(ridge.published)
        self.assertEqual(data("import_survey_products",{"survey_id":survey.pk})["created"],0)
        data("record_workshop_visit",{"source":"google","ordered":True})
        self.assertEqual(WorkshopVisit.objects.count(),1)
        self.assertEqual(McpWriteAudit.objects.count(),7)
        McpGrant.objects.update(revoked=True)
        self.assertEqual(self.rpc("tools/list",token=access).status_code,401)


    @override_settings(ALLOWED_HOSTS=["limona.ge","testserver"],CSRF_TRUSTED_ORIGINS=["https://limona.ge"])
    def test_browser_consent_csrf(self):
        cid=self.register()["client_id"]
        fields={"client_id":cid,"redirect_uri":self.uri,"response_type":"code","state":"state","scope":"mcp:read","code_challenge":self.challenge,"code_challenge_method":"S256","resource":self.resource}
        browser=Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        headers={"secure":True,"HTTP_HOST":"limona.ge"}
        consent=browser.get("/mcp/authorize",fields,**headers)
        self.assertEqual(consent.status_code,200)
        self.assertEqual(consent["Referrer-Policy"],"same-origin")
        self.assertContains(consent,'action="/mcp/authorize"')
        payload={**fields,"decision":"allow","write_access":"on","csrfmiddlewaretoken":browser.cookies["csrftoken"].value}
        self.assertEqual(browser.post("/mcp/authorize",payload,HTTP_ORIGIN="null",**headers).status_code,403)
        self.assertEqual(browser.post("/mcp/authorize",payload,HTTP_ORIGIN="https://evil.example",**headers).status_code,403)
        self.assertFalse(McpGrant.objects.exists())
        accepted=browser.post("/mcp/authorize",payload,HTTP_ORIGIN="https://limona.ge",**headers)
        self.assertEqual(accepted.status_code,302)
        self.assertIn("mcp:write",McpGrant.objects.get().scopes)


    def test_prospect_tools(self):
        from store.models import Prospect, McpWriteAudit
        cid=self.register()["client_id"]
        access=self.exchange(cid,self.authorize(cid,write=True)).json()["access_token"]
        def call(name,args):
            return self.rpc("tools/call",{"name":name,"arguments":args},access).json()["result"]
        def data(name,args):
            result=call(name,args)
            self.assertFalse(result.get("isError",False),result)
            return json.loads(result["content"][0]["text"])
        lead={"company":"Test Roofing","project":"Warehouse","source":"private_tender","source_reference":"T123","source_url":"https://example.com/tender","source_date":"2026-12-01","deadline":"2027-01-01","priority":"high","email":"info@example.com"}
        first=data("create_prospect",lead)
        self.assertTrue(first["created"])
        pk=first["id"]
        second=data("create_prospect",lead)
        self.assertEqual(second["id"],pk)
        self.assertTrue(second["duplicate"])
        self.assertEqual(Prospect.objects.count(),1)
        self.assertEqual(data("list_prospects",{"query":"warehouse","priority":"high"})["total"],1)
        self.assertEqual(data("list_prospects",{"status":"won"})["total"],0)
        self.assertEqual(data("get_prospect",{"prospect_id":pk})["source_reference"],"T123")
        data("update_prospect",{"prospect_id":pk,"status":"contacted","follow_up":"2026-12-24"})
        self.assertEqual(data("get_prospect",{"prospect_id":pk})["status"],"contacted")
        self.assertTrue(call("update_prospect",{"prospect_id":pk,"deadline":"invalid"})["isError"])
        self.assertTrue(call("create_prospect",{"company":" ","source":"other"})["isError"])
        self.assertTrue(call("create_prospect",{"company":"Test","source":"other","source_url":"ftp://example.com"})["isError"])
        self.assertEqual(McpWriteAudit.objects.filter(tool__in=["create_prospect","update_prospect"]).count(),2)
        self.client.logout()
        other=self.register()["client_id"]
        read=self.exchange(other,self.authorize(other)).json()["access_token"]
        self.assertEqual(self.rpc("tools/call",{"name":"create_prospect","arguments":lead},read).status_code,403)
        self.assertEqual(self.rpc("tools/call",{"name":"list_prospects","arguments":{}},read).status_code,200)
