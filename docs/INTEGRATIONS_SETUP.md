# External Integrations Setup Guide

All external integrations (Google OAuth, Gmail API, Facebook Page, Instagram Professional, and WhatsApp Business Cloud API) are **optional** and do not block core offline farm operations. Secret credentials are encrypted at rest using **Fernet symmetric encryption** (key stored in `d:\crm\data\.secrets.json`) and are never exposed in frontend code.

---

## 1. Google OAuth 2.0 Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a project (e.g., `Goat Farm CRM`).
2. Navigate to **APIs & Services -> OAuth consent screen**:
   - Choose **External** (or Internal for Google Workspace).
   - Add test users (your farm admin Gmail address) if in Testing mode.
3. Navigate to **APIs & Services -> Credentials -> Create Credentials -> OAuth client ID**:
   - Application type: **Web application**.
   - Authorized JavaScript origins:
     - `http://localhost:8000`
     - `http://localhost:5173`
   - Authorized redirect URIs:
     - `http://localhost:8000/api/v1/auth/google/callback`
4. Copy the **Client ID** and **Client Secret**.
5. Open **Settings -> Google, Gmail & Meta OAuth** in the CRM (logged in as Admin), paste your Client ID & Client Secret, and click **Save Integration Credentials**.

---

## 2. Gmail API Setup (for Email Reminders & Reports)

Google Sign-In (`openid email profile`) and Gmail Sending (`https://www.googleapis.com/auth/gmail.send`) are requested separately when needed:
1. In Google Cloud Console -> **APIs & Services -> Library**, search for **Gmail API** and click **Enable**.
2. In **OAuth consent screen -> Scopes**, add `https://www.googleapis.com/auth/gmail.send`.
3. In the CRM, go to **Settings -> Google, Gmail & Meta OAuth**:
   - Configure **Reminder Offsets** (e.g. `[3, 1, 0]` for 3 days before, 1 day before, and due date).
   - Enter comma-separated **Notification Email Recipients**.
   - Click **Save Integration Credentials**.
   - Click **Authorize Gmail Sending via Google OAuth** and grant permission.
   - Use **Test Gmail** to verify live email delivery and inspect **Notifications -> Gmail Delivery Logs**.

---

## 3. Facebook Page & Instagram Professional Setup (Meta Graph API)

This CRM connects **only ONE farm Facebook Page** and **ONE farm Instagram Professional account** (no multi-account management).

1. Visit [Meta for Developers](https://developers.facebook.com/) and create an App (**Business** type).
2. Add **Facebook Login for Business** and **Instagram Graph API** products.
3. Under **Facebook Login -> Settings -> Valid OAuth Redirect URIs**, add:
   - `http://localhost:8000/api/v1/social-media/meta/callback`
4. Ensure your Instagram account is a **Professional (Business/Creator)** account linked to your single Facebook Page.
5. In CRM **Settings -> Google, Gmail & Meta OAuth**, save your **Meta App ID** and **Meta App Secret**.
6. Go to **Social Media -> Account Connections** and click **Authorize Facebook Page & Instagram via Meta OAuth** (or paste a verified Page/IG Graph API token and click **Verify & Save Connection**).
7. Note: Instagram Graph API image publishing requires a publicly reachable image URL (`BACKEND_PUBLIC_URL`). On a local-only PC without a public tunnel, Facebook text/link posts or WhatsApp Click-to-Chat work directly, while Instagram image publishing requires exposing or hosting the image URL publicly.

---

## 4. WhatsApp Business Cloud API & Click-to-Chat Fallback

1. In your Meta Developer App, add the **WhatsApp** product.
2. Under **WhatsApp -> API Setup**, note your **Phone Number ID** and generate a permanent System User **Access Token**.
3. Go to **Social Media -> Account Connections**, select **WhatsApp Business Cloud API**, enter the Phone Number ID and Access Token, and click **Verify & Save Connection**.
4. **Click-to-Chat Fallback**: If WhatsApp Cloud API is not connected (or offline), the CRM automatically generates `https://wa.me/...` links in the **Social Media Post Composer** and **Customers** page so you can send pre-filled goat details, prices, or invoice updates through WhatsApp Web/Desktop with one click.
