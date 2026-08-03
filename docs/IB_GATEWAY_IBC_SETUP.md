# Unattended broker connection: IB Gateway + IBC

Runbook for replacing the manually-logged-in **TWS** with **IB Gateway driven by
IBC**, so an overnight session can start and survive without a human.

Written 2026-08-03 after the 2026-08-02 Sunday session was lost entirely: TWS had
auto-logged-off at 16:45 ET and the weekly hard logoff meant `AutoRestart` could
not re-authenticate. Nothing traded for 8 hours.

---

## 1. Why this is worth doing

Two separate problems, both structural:

| Problem | Impact today |
|---|---|
| TWS auto-logs-off **23:45 IL = 16:45 ET daily** | That is **45 minutes INSIDE our 16:00–09:30 ET window**. Even on weeknights when `AutoRestart=1` re-logins automatically, it interrupts a live session shortly after it starts. |
| **Sunday** is IBKR's weekly hard logoff | `AutoRestart` does not cover it. TWS exits completely and needs a manual login. This killed 2026-08-02 outright. |
| Current TWS is the **self-updating** build | IBC does **not** work with self-updating TWS — only offline/standalone builds. |

What IB Gateway + IBC fixes:

- **Gateway is only shipped as an offline/standalone build**, so it satisfies IBC's
  requirement by construction.
- **IBC types the username and password itself**, so it survives the weekly hard
  logoff — the thing TWS's own AutoRestart cannot do.
- Gateway is API-only (no charts, no workspace), so it uses far less memory and has
  a much smaller surface of dialogs that can block a session.
- The restart can be **moved out of our trading window** entirely.

---

## 2. What changes on our side

Almost nothing — this is a connection-layer swap:

- `config/paper_bot.yaml` → `connection.port: 7497` becomes **`4002`**
  (Gateway paper; Gateway live is 4001, TWS paper 7497, TWS live 7496).
- That is a config change, so **bump `STRATEGY_VERSION` and commit before running**
  (RULE 1).
- `scripts/session_supervisor.py` needs **no change** — `tws_up()` already reads
  host/port from the config, so it follows the port automatically.
- No engine/strategy change; the anchor test is unaffected.

Keep TWS installed. Rollback is one line: put `7497` back and launch TWS manually.

---

## 3. Prerequisites and cautions

- **Paper account only.** For a live account, IBKR Mobile 2FA makes truly
  unattended login impossible without the phone approval; IBC can enter
  credentials but you must still acknowledge the push. Our paper account has no
  2FA, which is what makes this work.
- **`config.ini` stores your IBKR password in plaintext.** It lives in `~/ibc/`,
  **outside this repo** — never move it inside, and `chmod 600` it. Consider
  putting `~/ibc` on an encrypted volume (the IBC user guide recommends this).
- **Known IBC bug — [issue #345](https://github.com/ibcalpha/ibc/issues/345):**
  token-based `AutoRestartTime` re-login fails on *unfunded* paper accounts (IBC
  clicks "Re-login" without filling credentials and the Gateway sticks). Our paper
  account **is** funded (we funded it to unlock real-time CME data), so this likely
  does not bite — but §7 uses a design that avoids the token path entirely, which
  makes it moot either way.

---

## 4. Install

### 4.1 IB Gateway (offline/standalone)

Download the **standalone** Gateway for macOS from IBKR:
<https://www.interactivebrokers.com/en/trading/ibgateway-latest.php>
(the "stable" channel is the right choice; installers live under
`https://download2.interactivebrokers.com/installers/ibgateway/<channel>-standalone/`).

Install it, then **launch it manually once** and log into the **paper** account.
You must do this before automating, to:

1. Confirm the credentials work and accept any first-run dialogs.
2. Read the version from the title bar / About box — you need its **major version**
   for IBC (e.g. build `10.34.1c` → major `10.34`).

### 4.2 IBC

Latest release is **3.24.1** (2026-07-02):
<https://github.com/IbcAlpha/IBC/releases/latest> — take the macOS asset
(`IBCMacos-3.24.1.zip`).

```bash
sudo unzip ~/Downloads/IBCMacos-3.24.1.zip -d /opt/ibc
sudo chmod -R o+rx /opt/ibc
sudo chmod o+x /opt/ibc/*.sh /opt/ibc/scripts/*.sh

mkdir -p ~/ibc
cp /opt/ibc/config.ini ~/ibc/config.ini
chmod 600 ~/ibc/config.ini
```

---

## 5. Configure Gateway's API settings

Launch Gateway manually, then **Configure → Settings**:

- **API → Settings**
  - ☑ Enable ActiveX and Socket Clients
  - **Socket port = 4002**
  - ☐ **Read-Only API — must be OFF** (we place real orders)
  - ☑ Download open orders on connection *(the bot's clean-slate relies on seeing
    leftover orders across clients via `reqAllOpenOrders`)*
  - Trusted IPs → add `127.0.0.1`
- **API → Precautionary Settings**
  - Check the **size limit**. In TWS this preset capped us at **5 contracts**,
    which is why `sizing.max_contracts: 5` exists and why our effective risk is
    ~0.9–1.5% instead of the intended 0.5%. If Gateway's limit is higher or can be
    raised, we can finally size to the validated policy — but treat that as a
    **separate, deliberate change** with its own version bump, not a side effect of
    this migration.
- **Configuration → Settings → General**
  - Set the **timezone to `America/New_York`**. The strategy is ET-native
    (CLAUDE.md), and restart times below are interpreted in the Gateway's own
    timezone — matching them removes a whole class of off-by-7-hours mistakes.

Then quit Gateway so IBC can own it from here on.

---

## 6. `~/ibc/config.ini`

The settings that matter. Everything else can stay at its default.

```ini
# --- credentials -----------------------------------------------------------
IbLoginId=<your IBKR username>
IbPassword=<your IBKR password>
TradingMode=paper

# --- unattended dialog handling -------------------------------------------
AcceptNonBrokerageAccountWarning=yes   # the paper-account warning dialog
AcceptIncomingConnectionAction=accept  # auto-accept the bot's API connection
AllowBlindTrading=yes                  # don't block orders on missing mkt data
ExistingSessionDetectedAction=primary  # take over if a stale session is holding on

# --- API ------------------------------------------------------------------
ReadOnlyApi=no                         # MUST be no — we place orders
OverrideTwsApiPort=4002

# --- restart scheduling (see §7) ------------------------------------------
AutoRestartTime=11:45 AM               # ET, well outside the 16:00-09:30 window
SaveTwsSettingsAt=11:30 AM

# --- 2FA resilience (harmless on a paper account with no 2FA) -------------
ReloginAfterSecondFactorAuthenticationTimeout=yes
SecondFactorAuthenticationExitInterval=60
```

Two settings deserve emphasis:

- **`ReadOnlyApi=no`** — the single most likely silent failure. If this is `yes`,
  the bot connects, warms up, finds setups, and every order is rejected.
- **`ExistingSessionDetectedAction=primary`** — without it, a leftover session
  leaves IBC sitting on a "manual" dialog forever, which is exactly the kind of
  silent hang that costs a night.

---

## 7. Restart scheduling — the important design decision

Gateway **must** restart daily; the only question is when and how.

**When:** our window is 16:00 → 09:30 ET, leaving 09:30–16:00 ET free. Put the
restart mid-window-gap, e.g. **11:45 ET**. This is the single biggest win over the
status quo, where the logoff lands 45 minutes *into* the session.

**How — two options:**

| | Token-based (`AutoRestartTime`) | Full credentialed re-login |
|---|---|---|
| Mechanism | Gateway restarts using a saved token, no credentials | IBC is stopped and started; it types username/password |
| Speed | Fast | ~30–60s slower |
| Weekly hard logoff | **Does not survive it** | **Survives it** |
| Issue #345 risk | Yes on unfunded paper accounts | None — never uses the token path |

`AutoRestartTime` alone leaves the weekly logoff unsolved, which is the exact
problem we are trying to fix. So configure both: `AutoRestartTime` for the daily
convenience, **plus** a launchd job that does a full IBC restart daily so a fresh
credentialed login happens every day and the weekly logoff is never reached in a
degraded state.

`~/Library/LaunchAgents/com.eitan.ibgateway.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.eitan.ibgateway</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>/opt/ibc/gatewaystartmacos.sh</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>TWOFA_TIMEOUT_ACTION</key><string>restart</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>/tmp/ibgateway.out.log</string>
  <key>StandardErrorPath</key><string>/tmp/ibgateway.err.log</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.eitan.ibgateway.plist
```

`KeepAlive` restarts Gateway automatically if it ever dies — so a crash mid-session
self-heals, and our supervisor's `wait_until_launchable()` then reconnects the bot
on its own.

Before that, edit `/opt/ibc/gatewaystartmacos.sh` and set:

```bash
TWS_MAJOR_VRSN=10.34          # from §4.1 — WITH the dot on macOS
IBC_INI=~/ibc/config.ini
IBC_PATH=/opt/ibc
TRADING_MODE=paper
TWOFA_TIMEOUT_ACTION=restart
```

> `TWS_MAJOR_VRSN` format differs by platform: macOS keeps the dot (`10.34`),
> Linux omits it (`1034`). A wrong value here is the most common IBC install
> failure.

**A note on timezones:** launchd schedules in *system* local time (Israel), while
`AutoRestartTime` is in the *Gateway's* timezone (set to ET in §5). ET and Israel
do not change DST on the same dates, so the offset drifts between 6h and 7h a few
weeks a year. Our free window is 6.5 hours wide, so a 1-hour drift is harmless —
but don't schedule anything within an hour of 09:30 or 16:00 ET.

---

## 8. Cut over

```bash
# 1. Foreground smoke test — watch it log in with your own eyes
/bin/bash /opt/ibc/gatewaystartmacos.sh

# 2. In another shell, confirm the API is listening
nc -z 127.0.0.1 4002 && echo "Gateway API up on 4002"

# 3. Confirm the bot can talk to it
.venv/bin/python scripts/ib_smoke_test.py    # or a short paper_bot run

# 4. Point the bot at Gateway, bump the version, commit (RULE 1)
#    config/paper_bot.yaml:  port: 7497  ->  4002
```

Verification checklist before trusting it overnight:

- [ ] `nc -z 127.0.0.1 4002` succeeds with no human at the keyboard
- [ ] Gateway survives a **manual `kill`** and comes back via `KeepAlive`
- [ ] Gateway survives the **scheduled restart** without a login prompt
- [ ] **It survives a Sunday** — the real test. Do not declare victory until one
      Sunday reopen has been observed unattended.
- [ ] An order actually fills (proves `ReadOnlyApi=no` and the size preset)

---

## 9. Rollback

`config/paper_bot.yaml` → `port: 7497`, `launchctl unload` the plist, launch TWS
manually. TWS stays installed throughout, so this is always available.

---

## Sources

- [IbcAlpha/IBC](https://github.com/IbcAlpha/IBC) · [user guide](https://github.com/IbcAlpha/IBC/blob/master/userguide.md) · [config.ini reference](https://github.com/IbcAlpha/IBC/blob/master/resources/config.ini) · [releases](https://github.com/IbcAlpha/IBC/releases/latest)
- [IBC issue #345 — AutoRestart token re-login on paper accounts](https://github.com/ibcalpha/ibc/issues/345)
- [IB Gateway download](https://www.interactivebrokers.com/en/trading/ibgateway-latest.php) · [TWS API initial setup](https://interactivebrokers.github.io/tws-api/initial_setup.html)
