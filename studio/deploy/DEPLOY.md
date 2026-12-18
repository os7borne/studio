# Deploying studio online, privately

> **On a VPS that already runs Caddy (or nginx) with Cloudflare-proxied DNS, use the native route below.** It runs studio as a systemd service on `127.0.0.1`
> behind your existing web server. The Docker and tunnel steps further down are for a clean VPS.

## PDF and PNG export needs a browser

PDF and PNG exports are drawn by a headless Chrome or Chromium, so the server needs one. `install-vps.sh` uses the one it finds (`google-chrome`, `chromium`, ...) or installs `chromium` through apt, installs the Carlito and Liberation fonts, and writes `STUDIO_CHROME=<path>` into `/etc/studio/studio.env`. The Docker image already contains them. If none can be installed (Ubuntu's `chromium` is a snap, which a service cannot run), install Google Chrome yourself and set `STUDIO_CHROME`; without a browser only PDF and PNG are off. Plan about 500 MB of free memory for a render (the unit allows 800 MB); renders run one at a time. In a container set `STUDIO_CHROME_NO_SANDBOX=1`. Web fonts (the display typeface) load from Google Fonts when the server is online; offline, a fallback is used.

## Native install on a VPS (Caddy + Cloudflare Access)

Copy the repo to `/opt/studio/src` on the server and run `sh /opt/studio/src/studio/deploy/install-vps.sh` as root. It creates `/opt/studio` (code and venv), `/srv/studio` (workspace and decks), `/etc/studio/studio.env` and `studio.service` (port 3016, not started yet).
Below, `studio.example.com` is your hostname and `203.0.113.10` your server's public address.

0. **Gotcha, certificates:** Caddy gets its Let's Encrypt certificate through Cloudflare, and Access blocks that check. Add an Access application `studio-acme` for `studio.example.com` path `.well-known/acme-challenge/*` with a Bypass policy (Everyone). 
1. **DNS:** in Cloudflare add `studio.example.com` (A, `203.0.113.10`, proxied/orange cloud).
2. **Access:** Zero Trust > Access > Applications > Self-hosted, domain `studio.example.com`. Policy `People` (Allow, your email) and policy `Agents` (Service Auth, your service token). Copy the AUD tag.
3. **VPS:** put team name and AUD in `/etc/studio/studio.env`, then:
   ```
   sudo -u studio /opt/studio/venv/bin/studio token add claude-code --scope write --workspace /srv/studio
   systemctl enable --now studio
   ```
4. **Caddy:** add `Caddyfile.snippet` to `/etc/caddy/Caddyfile`, then `caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy`.
5. Run the checks in section 6 below. Direct requests to the origin IP get 401 even if they skip Cloudflare, because studio verifies the Access token itself.
6. The VPS has no Chromium, so rendered checks and new thumbnails are skipped there. Run `studio check` and build thumbnails on your Mac before syncing decks.

Result: `https://studio.yourdomain.com` shows a login (Cloudflare Access) before anything loads. Your agents connect to
`https://studio.yourdomain.com/mcp` by signing in (or with a service token plus a studio token). Nothing else can reach it.

```
you (browser) ──┐                                   ┌─ Access login: only your emails
agent (MCP)  ───┴─► Cloudflare ─► Tunnel ─► studio ─┤
                                  (outbound only)   └─ /mcp: Access service token + studio bearer token
```
studio listens on 127.0.0.1 or an internal Docker network only. The VPS needs no open inbound port.

## 1. Put studio on the VPS (Docker)

```
git clone <your repo> && cd <repo>/studio/deploy
cp .env.example .env
```
Leave `.env` for step 3. The workspace (your decks, `.studio/tokens.json`, audit log) lives in the `studio-data` volume.
To use your existing decks, copy them into the volume's `decks/` folder.
No Docker? Use `studio.service` (systemd) instead and run `pip install .` into `/opt/studio/venv`.

## 2. Create the tunnel (Cloudflare dashboard)

Zero Trust > Networks > Tunnels > Create a tunnel > Cloudflared. Name it `studio`, copy the token into `CLOUDFLARE_TUNNEL_TOKEN` in `.env`.
Add a public hostname: `studio.yourdomain.com`, service `HTTP`, URL `studio:8780` (systemd install: `localhost:8780`).

## 3. Protect it with Access

Zero Trust > Access > Applications > Add > Self-hosted. Application domain: `studio.yourdomain.com` (whole host, no path).
- Policy 1, name `People`, action Allow, include: Emails: your address (add teammates here).
- Policy 2, name `Agents`, action **Service Auth**, include: Service Token: create one per agent under Access > Service Auth > Create Service Token. Save its Client ID and Client Secret (shown once).
Open the application's overview and copy the **Application Audience (AUD) tag**. Your team name is the `myteam` in `myteam.cloudflareaccess.com`.
Put both in `.env` as `STUDIO_CF_AUD` and `STUDIO_CF_TEAM`.

## 4. Start it and make agent tokens

```
docker compose up -d --build
docker compose exec studio studio token add claude-code --scope write
docker compose exec studio studio token add reviewer --scope read
```
Each token is printed once. `studio host` refuses to start until Access is configured and a token exists, so run the `token add` first if the container exits.
`write` can change decks. `read` can only list and read.

## 5. Connect an agent

Any MCP-capable agent works (Claude Code, Codex, opencode, Hermes, Cursor, ...). The commands below use Claude Code as an example; other agents take the same address and, if they cannot sign in, the same three headers in their remote-server settings.

**By signing in (recommended).** Set `STUDIO_PUBLIC_URL` and add the Cloudflare bypass in "Let agents sign in" at the end of this file. Then an agent needs only the address:
```
claude mcp add --transport http studio https://studio.yourdomain.com/mcp
```
A browser opens, you sign in and press Approve. No secret is pasted.

**With pasted credentials.** Each request needs the Access service token headers and the studio bearer token.

Claude Code:
```
claude mcp add --transport http studio https://studio.yourdomain.com/mcp \
  --header "CF-Access-Client-Id: <client id>" \
  --header "CF-Access-Client-Secret: <client secret>" \
  --header "Authorization: Bearer <studio token>"
```
opencode, Codex, Hermes and other agents take the same URL and three headers in their MCP settings (remote / streamable HTTP server).
If an agent cannot send custom headers, use SSH instead: `ssh vps docker compose exec -T studio studio mcp --workspace /data` as a stdio server.

## 6. Check that it is locked

```
curl -i https://studio.yourdomain.com/                    # expect a redirect to the Access login, not the library
curl -i https://studio.yourdomain.com/mcp -d '{}'          # expect 401 (with sign-in on it carries a WWW-Authenticate pointer) or 302/403
curl -i https://studio.yourdomain.com/oauth/authorize      # expect a redirect to the Access login
curl -i https://studio.yourdomain.com/health               # health may answer; it reveals nothing
```
Then sign in in a browser (library and editor work), and run `list_decks` from the agent.

## People, roles and history

Cloudflare Access proves who someone is. studio decides what they can do. Anyone who passes Access but is not listed gets nothing.
```
studio user add you@example.com --role admin --workspace /srv/studio      (the first one, from the command line)
studio user add asha@example.com --role commenter --decks quarterly=viewer   (roles: viewer, commenter, editor, admin)
studio user list | remove EMAIL
```
Admins can also do this from the library: the People button. Add the same email to the Cloudflare Access `People` policy, or they cannot log in.
- viewer reads, commenter also comments, editor also edits text, changes slides and restores versions, admin also manages people.
- `--decks name=role` (or `none`) gives one person a different role on one deck.
- Agent tokens: `write` acts as an editor on every deck, `read` as a viewer.
- **History:** every deck keeps `<deck>/.history/` (who changed what, via a person or an agent, plus a restorable copy of deck.json, edits.json and sources.json). The library shows who created each deck and the last change, and a History button restores earlier versions. Decks that existed before history started show "Creator not recorded".
- **Never `rsync --delete` decks onto the server:** it would wipe `.history`, live comments and live edits. Sync code only; change decks through the editor, the agent, or pull the server's copy down first.

## Running it

- **Audit log:** `.studio/audit.log` in the workspace: every save, slide change and MCP write, with who and when. Reads and refused logins are not logged there (see `journalctl -u studio` and Cloudflare Access logs).
- **Revoke an agent:** `studio token revoke claude-code` (and delete its service token in Cloudflare). Takes effect immediately.
- **Back up** the `studio-data` volume, or keep `decks/` in git. Every slide change also keeps `deck.json.bak`.
- **Update:** `git pull && docker compose up -d --build`.
- **Share a finished deck without exposing the rest:** `studio export decks/<name> --view` gives a view-only file with no editing, comments or Context panel. Send the file, or host it on a separate Access application.

## What protects what

| Threat | Defence |
|---|---|
| Anyone on the internet opens the library | Cloudflare Access login; studio also verifies the signed Access token itself |
| Someone reaches the VPS directly, bypassing Cloudflare | No open port; studio listens on loopback or the internal network only; without a valid Access token it answers 401 |
| A leaked service token | Useless without a studio bearer token for `/mcp`; revoke either one |
| A read-only agent changes things | Token scope is enforced in the server; the attempt is logged |
| A malicious web page makes your browser save edits | Cross-site writes are refused (Origin and Sec-Fetch-Site) |
| Password guessing | Repeated failures from one address are blocked for five minutes |

## Not covered

- Agents obey instructions; the server checks structure, not truth. Read the audit log and the `.bak` files if an agent behaves oddly.
- Anyone you add to the People policy can edit every deck.
- Sources and comments may name private files; keep them out of any view-only export you share.

## Let agents sign in (OAuth)

Set `STUDIO_PUBLIC_URL=https://your.host` and restart. Agents can then connect with only the address (`claude mcp add --transport http studio https://your.host/mcp`): a browser opens, the person signs in through Cloudflare Access and presses Approve.

Cloudflare Access must let the agent reach the token endpoints without a login. Add one Access application, policy action **Bypass**, Include **Everyone**, for these paths on your host: `/mcp`, `/oauth/token`, `/oauth/register`, `/oauth/device_authorization`, `/.well-known/oauth-protected-resource`, `/.well-known/oauth-authorization-server`. Do **not** bypass `/oauth/authorize` or `/oauth/device` (the code page): it must stay behind the person login, because the person who signs in there is who the agent acts as. These paths protect themselves: `/mcp` needs a studio token (`stuo_` from signing in, or the pasted `stu_`), registration is rate limited, and tokens are random, hashed at rest and short lived.

One consequence: with `/mcp` open at the edge, a pasted `stu_` token no longer needs the Cloudflare service token as a second lock. If you want both locks for pasted tokens, do not bypass `/mcp` and use sign-in only for agents that can send the Cloudflare headers.

## Running studio commands on the server

Run `studio token ...` and `studio user ...` as the service account (`sudo -u studio studio token add NAME --scope write --workspace /srv/studio`). If you run them as root, studio hands the file back to the service account, but a file left owned by root makes the server reject every token. The server prints `cannot read .../tokens.json` to its log when that happens.
