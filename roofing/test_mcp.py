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
    def authorize(self,client_id):
        fields={"client_id":client_id,"redirect_uri":self.uri,"response_type":"code","state":"test-state","scope":"mcp:read","code_challenge":self.challenge,"code_challenge_method":"S256","resource":self.resource}
        self.assertEqual(self.client.get("/mcp/authorize",fields).status_code,302)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/mcp/authorize",fields),"LIMONA")
        response=self.client.post("/mcp/authorize",{**fields,"decision":"allow"})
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
        self.assertEqual(len(tools),5)
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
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
