import os
import unittest
from unittest.mock import patch

with patch.dict(os.environ, DATABASE_URL="sqlite://"):
    from app import app


class PublishingTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, KIJIROBO_TOKEN="test-only", SITE_URL="https://example.org")
        env.start()
        self.addCleanup(env.stop)
        self.client = app.test_client()
        self.auth = {"Authorization": "Bearer test-only"}
        self.data = {"title": "新しい記事", "body": "<p>本文</p>", "published": False}

    def test_auth(self):
        self.assertEqual(self.client.post("/api/articles", json=self.data).status_code, 401)
        self.assertTrue(self.client.get("/api/check", headers=self.auth).json["ok"])
        with patch.dict(os.environ, KIJIROBO_TOKEN=""):
            self.assertEqual(self.client.get("/api/check", headers=self.auth).status_code, 503)

    def test_lifecycle(self):
        draft = self.client.post("/api/articles", headers=self.auth, json=self.data).json
        path = f"/blog/{draft['id']}"
        self.assertEqual(draft["url"], "https://example.org" + path)
        self.assertEqual(self.client.get(path).status_code, 404)
        for page in ("/", "/blog"):
            self.assertNotIn(self.data["title"], self.client.get(page).text)
        api = f"/api/articles/{draft['id']}"
        self.data.update(title="公開記事", published=True)
        result = self.client.post(api + "/publish", headers=self.auth, json=self.data)
        self.assertEqual(result.json, draft)
        for page in ("/", "/blog", path):
            self.assertIn("公開記事", self.client.get(page).text)
        self.data.update(body='<h2>変更</h2><script>alert(1)</script><img onerror="alert(1)">')
        self.assertEqual(self.client.patch(api, headers=self.auth, json=self.data).json, draft)
        html = self.client.get(path).text
        self.assertIn("<h2>変更</h2>", html)
        self.assertNotIn("alert(1)", html)

    def test_direct(self):
        self.data.update(published="false")
        self.assertEqual(self.client.post("/api/articles", headers=self.auth, json=self.data).status_code, 400)
        self.data.update(published=True, title="即時公開")
        response = self.client.post("/api/articles", headers=self.auth, json=self.data)
        self.assertIn("即時公開", self.client.get(response.json["url"]).text)


class ContactTest(unittest.TestCase):
    def test_external_links(self):
        client = app.test_client()
        for path, count in (("/", 2), ("/blog", 1), ("/blog/1", 1)):
            html = client.get(path).text
            self.assertEqual(html.count('href="https://tax-lawyer.biz/contact/"'), count)
            self.assertNotIn("送信は休止", html)
            self.assertNotIn("mailto:", html)

    def test_contact_redirect(self):
        client = app.test_client()
        for path in ("/contact", "/contact/"):
            response = client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.location, "https://tax-lawyer.biz/contact/")
        self.assertEqual(client.post("/contact").status_code, 405)
