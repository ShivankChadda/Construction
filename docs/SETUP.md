# Setup

About half a day of work, spread over one or two days because Meta reviews the display name and the message template. Do steps 2–4 first so those reviews run while you do the rest.

## 1. Collect the details (15 minutes)

Fill in a copy of `config/roster.example.yaml` (save it as `config/roster.yaml`):

- KEC's GSTIN, and Kailash Construction's GSTIN and registered address (under `companies:`). Each indent prints "Bill to" one of them, and the bot checks every shop bill against that name and GSTIN. If any other entity buys material, add it there too
- Optional: which company each site's work is normally for (`company: KC` on the site). The bot still asks every time; this only flags an item bought for the other company
- Your father's full name, initials and title (printed as the signature)
- Name and WhatsApp number of every engineer and supervisor, and their site
- Abbas's number, your father's number, and your own (as observer)
- Office staff who watch the group (Himani, Sowmya) with `role: office`. Give **one** of them `monitor: true`: she gets the morning list of anything stuck and a one-line update at every stage
- Krishna with `role: accounts`: he records every shop bill against its indent and adds the Tally voucher number
- Vijay with `role: buyer`: he collects printed indents and buys
- Vendors you already buy from, with the spellings people use ("Om", "Ome")
- How people write each site in the group. If "N/C" means Nancowry/Kamorta, add `n/c` to Kamorta's aliases

## 2. The Purchase Desk number (30 minutes)

Buy a new SIM and put it in a spare phone that can receive SMS. The number must **not** be on WhatsApp already. If it is, delete that WhatsApp account first (Settings → Account → Delete account).

## 3. Meta: WhatsApp Business Platform (1 hour, then wait for review)

1. <https://business.facebook.com>: create a business portfolio in KEC's name. Use your own long-standing Facebook profile with two-factor authentication on. Don't make a separate "KEC" profile: Meta disables those, and the owner's access goes with it. Add a second admin with full control (Settings → Users → People) so one locked profile can't lock out the company.
2. **Settings → Business info → Edit**: fill in the legal name, full address with PIN code, business phone (one printed on the GST or Udyam certificate, not the new SIM), website <https://shivankchadda.github.io/kec-site/> and email. Without these Meta refuses to add a number ("your business has not met WhatsApp's policy requirements").
3. <https://developers.facebook.com> → **My Apps → Create app**. Pick the **WhatsApp** use case ("Connect with customers through WhatsApp") and link the business portfolio. Meta also creates a test number and a "Test WhatsApp Business Account"; leave them, they're useful for testing.
4. **Add the number** in business.facebook.com → **Settings → Accounts → WhatsApp accounts → + Add → Create a new WhatsApp account** (the App Dashboard's Add phone number popup failed for KEC; this route worked). Choose **Add a new number**, enter the SIM's 10 digits, verify by SMS, display name "Kailash Purchase Desk", category Professional Services. Create a **new** Messaging account for it, currency **INR**, time zone Asia/Kolkata. Meta reviews the business and the name within a day or two.
5. **Settings → Billing and payments**: add a card to that new Messaging account. Check its currency is INR first; it locks once a card is attached. Meta charges only for template messages, and this bot sends very few.
6. **Permanent token**: Settings → Users → **System users** → Add (Admin) → **Assign assets**: the app (full control) **and** the new WhatsApp account (full control) → **Generate token** with `whatsapp_business_messaging` and `whatsapp_business_management`, expiry **Never**. Save it as `WA_ACCESS_TOKEN`. Don't use the 24-hour test token.
7. Copy these into a safe note for step 6:
   - **Phone number ID** (`WA_PHONE_NUMBER_ID`): Meta's dashboard shows it only for the test number now. You get KEC's from the bot in step 6.
   - **App secret** (App settings → Basic) → `WA_APP_SECRET`
   - Make up a long random string → `WA_VERIFY_TOKEN`
8. **App settings → Basic**: Privacy policy URL <https://shivankchadda.github.io/kec-site/privacy.html>, then **Publish** (left sidebar of the app dashboard) to take the app out of development. Until it's published, real messages may not reach the bot.

KEC's own number won't send or receive anything until step 6 registers it with Meta. Until then, build and test with the test number: on the Step 1. Try it out page, add up to 5 phones under **To** and use the test number's Phone number ID.

## 4. Meta: the one message template (10 minutes, then wait for review)

WhatsApp Manager → **Message templates → Create**:

- Category: **Utility**. Name: `action_required`. Language: **English**.
- Body: `Your KEC purchase order has an update: {{1}}. Tap Show details to view the order and respond.` (Meta's check rejected vaguer wording as marketing.)
- Sample for {{1}}: `Purchase slip PS-0042 (₹1,55,000) is waiting for your approval`
- Button: **Custom** (quick reply) → `Show details`
- Validity period: turn on and pick **12 hours**. The screen says the default is 10 minutes, so a phone that's offline briefly would miss the reminder.

The bot only uses it when someone hasn't messaged the Purchase Desk for 24 hours (Meta's rule).

## 5. Server and web address (45 minutes)

1. Rent a small Linux server: AWS Lightsail (Mumbai) or DigitalOcean (Bangalore), Ubuntu 24.04, 1 vCPU / 1 GB RAM, about ₹500–800 a month.
2. In the provider's firewall, allow ports **80** and **443**.
3. Point a web address at the server's IP with a DNS **A record**, for example `purchases.yourcompany.in`. If you have no domain, a free DuckDNS name works.
4. Install Docker on the server:
   ```bash
   curl -fsSL https://get.docker.com | sh
   ```

## 6. Install the bot (30 minutes)

On the server:

```bash
git clone -b claude/construction-purchase-approval-ooqlxi https://github.com/ShivankChadda/Construction.git purchasebot
cd purchasebot
```

The repository is private, so Git asks for your GitHub username and a password. Use a GitHub **personal access token** with read access to the repository (GitHub → Settings → Developer settings → Fine-grained tokens).

Then:

```bash
bash scripts/configure.sh      # asks for the web address and keys (typed hidden), writes .env
nano config/roster.yaml        # paste the roster from step 1
docker compose run --rm bot purchasebot wa-numbers   # shows KEC's Phone number ID
bash scripts/configure.sh      # run again and enter that Phone number ID
docker compose run --rm bot purchasebot wa-register 482915   # pick your own 6 digits, once
docker compose run --rm bot purchasebot wa-subscribe MESSAGING_ACCOUNT_ID   # asset_id in WhatsApp Manager's address bar, once
docker compose up -d --build
docker compose run --rm bot purchasebot check
curl https://YOUR-DOMAIN/healthz
```

`wa-register` connects KEC's number to the Cloud API; Meta has no button for this. The 6 digits become the number's two-step verification PIN, so write them down. Run it again after Meta approves a display name change. More than 10 attempts in 3 days locks registration for 3 days.

`check` lists every person it found and which keys are still missing. Caddy gets the HTTPS certificate on its own within a minute.

**Back up two things:** the `.env` file and the `data/` folder (the database, PDFs and `signing.key`). The bot also uploads a database backup to Google Drive every day once step 8 is done. Without `signing.key`, old slips can't be verified.

## 7. Connect WhatsApp to the server (10 minutes)

developers.facebook.com → your app → **WhatsApp → Configuration → Webhook → Edit**:

- Callback URL: `https://YOUR-DOMAIN/webhook`
- Verify token: your `WA_VERIFY_TOKEN`
- Click **Verify and save**, then **subscribe to `messages`**.

## 8. Google Drive and Sheets (30 minutes)

Use the Google account that should own the files, for example the office Gmail.

1. <https://console.cloud.google.com> → create a project → **APIs & Services → Library**: enable **Google Drive API** and **Google Sheets API**.
2. **Google Auth Platform** (formerly "OAuth consent screen"):
   - **Branding**: app name "KEC Purchase Desk" and your email.
   - **Audience**: External, then **Publish app** so it shows "In production". Do this before signing in. Sign-ins made in Testing mode stop working after 7 days.
   - **Clients → Create client → Desktop app**. Note the client ID and secret.
3. On your laptop (the sign-in opens a browser):
   ```bash
   git clone -b claude/construction-purchase-approval-ooqlxi https://github.com/ShivankChadda/Construction.git && cd Construction
   pip install -e .
   GOOGLE_OAUTH_CLIENT_ID=… GOOGLE_OAUTH_CLIENT_SECRET=… purchasebot google-auth
   ```
   Google warns that the app is unverified: click **Advanced → Go to KEC Purchase Desk**. It's your own app, and it can only see files it creates. The command prints `GOOGLE_OAUTH_REFRESH_TOKEN=…`.
4. Create the folder and the Purchase Register sheet:
   ```bash
   GOOGLE_AUTH_MODE=oauth GOOGLE_OAUTH_CLIENT_ID=… GOOGLE_OAUTH_CLIENT_SECRET=… GOOGLE_OAUTH_REFRESH_TOKEN=… purchasebot google-setup
   ```
   It prints `GOOGLE_DRIVE_ROOT_FOLDER_ID` and `GOOGLE_SHEET_ID`.
5. On the server, add all five Google values to `.env`, set `GOOGLE_AUTH_MODE=oauth`, and run `docker compose up -d`.

Why not a service account? Google service accounts have no Drive storage of their own, so they can't upload PDFs into a normal Gmail Drive. They work only with a Google Workspace *shared drive*. If you have one, set `GOOGLE_AUTH_MODE=service_account` and `GOOGLE_SERVICE_ACCOUNT_FILE`, and share the shared drive with the service account.

## 9. Claude and Sarvam keys (15 minutes)

- **Claude** reads messy posts and photos: <https://console.anthropic.com> → add credits → **API keys** → `ANTHROPIC_API_KEY`.
- **Sarvam** transcribes Hindi voice notes: <https://dashboard.sarvam.ai> → API key → `SARVAM_API_KEY`.

Add both to `.env` on the server and run `docker compose up -d`. Without Claude, the bot falls back to a basic reader that understands only lines like "cement 50 bag". Without Sarvam, voice notes get a "please type it" reply. Reading shop bill photos also needs Claude.

### Zoho Books: last rates on the approver's list (15 minutes, optional but recommended)

The approver's list shows the last rate paid for each item. Those rates come from shop bills the bot records, and from Zoho Books once it is connected (read-only).

1. Sign in at <https://api-console.zoho.in> with the Zoho login that has the **construction company's** Books organisation → **Add Client → Self Client → Create**. Note the **Client ID** and **Client Secret**.
2. **Generate Code** tab: scope `ZohoBooks.bills.READ,ZohoBooks.settings.READ`, time duration **10 minutes**, description "purchase bot" → **Create**. Copy the code.
3. Within those 10 minutes, on the server: `bash scripts/configure.sh` → Enter through the questions → answer **y** to "Connect Zoho Books" → paste the Client ID, Secret and code. It picks the organisation (asks if there are several) and stores the access without showing it.
4. `docker compose up -d --force-recreate bot && docker compose run --rm bot purchasebot zoho-sync` — copies a year of bill rates. Zoho allows 1,000+ API calls a day, so a big history finishes over a couple of nights; after that it refreshes daily at 3 am.

## 10. Test run with three phones (30 minutes)

Sit with Abbas and your father, or use three phones whose numbers are in the roster.

1. Everyone sends **hi** to the Purchase Desk. Each person gets their own help message.
2. In the group, someone posts a small real requirement. Himani forwards it to the Purchase Desk, taps **🖨 Full list** and prints it.
3. Abbas sends a decision like `D1 Om Traders 180` and taps **Send for approval**.
4. Your father replies **haan**. Himani taps **🖨 Indents** and prints; scan the indent's QR code.
5. Krishna sends a photo of the shop bill, taps **Record bill**, and replies with the Tally voucher number.
6. Abbas sends `dispatch PS-1 Diglipur AN01F3868`, taps **Issue slip**, and prints the Delivery Slip. The engineer ticks, signs and sends its photo.
7. Send `records` from your phone and open the link: the item should show all six steps. Check the Google Sheet and Drive.

## 11. Go live with the team

1. Message the group: requirements are posted here as before, and the office forwards them. Every delivery now comes with a printed Delivery Slip: tick it, sign it, and send a photo to the Purchase Desk.
2. Everyone not yet done sends **hi** to the Purchase Desk once.
3. For the first week, check the evening summary with your father.
4. If the bot was tried out before this day, close what that left open, so the counts, reminders and morning list start at zero. First see what it would close; this changes nothing:
   ```bash
   docker compose run --rm bot purchasebot close-backlog
   ```
   Then close it. A copy of the database is saved in `data/backups/` first:
   ```bash
   docker compose run --rm bot purchasebot close-backlog --yes
   ```
   It closes only what was logged before today; add `--before 2026-12-16` to choose another day. Nothing is deleted: each item stays on the records page marked *Closed at go-live*. Old indents now say "closed, do not supply" when a shop scans them, and new document numbers carry on from the old ones.

## Later

- **Add or change a person** without opening an editor (it checks the result before saving, and keeps a copy in `config/roster.yaml.bak`):
  ```bash
  docker compose run --rm -v "$PWD/config:/cfg" bot purchasebot person Sowmya --role office --phone 98XXXXXXXX --roster /cfg/roster.yaml
  ```
  Then `docker compose restart bot`. Use `--monitor` to make someone the overseer, `--site NIC` for engineers. A person's phone number is their identity, so update it before they switch numbers. Vendors: edit `config/roster.yaml`.
- **Add a buying company, or set its GSTIN** (same checks and backup):
  ```bash
  docker compose run --rm -v "$PWD/config:/cfg" bot purchasebot company "Kailash Construction" --gstin 35XXXXXXXXXXXXX --address "Port Blair" --roster /cfg/roster.yaml
  ```
  Its code (KC) comes from the initials; give `--code` if two companies would get the same one. `--sites DIG,KAM` marks the sites whose work is normally for it. Then `docker compose restart bot`. `purchasebot check` lists the companies.
- **Records page**: anyone with role approver, observer, accounts, office or logistics sends `records` to the Purchase Desk and gets a private link. The link key is created on first use in `data/records.key`; delete that file to invalidate every link.
- **Update the bot**: `git pull`, then `docker compose up -d --build`.
- **Something looks wrong**: `docker compose logs --tail 100 bot`.
