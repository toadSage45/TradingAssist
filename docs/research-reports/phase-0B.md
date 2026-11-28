# Phase 0B Research Report: Regulatory, Market-Rule & Broker Verification (V01–V35)

> **Provenance:** Gemini Deep Research output for prompt 0B in `docs/research-prompts/phase-0-foundations.md`. The user pasted it into the Claude session on 2026-11-28, and it is saved here as received.
> **Formatting note:** the paste flattened the report's tables into run-on lines. They are kept as received, with line breaks added between tables and sections. The machine-readable YAML is wrapped in a code fence. No wording was changed.
> **Status:** this is the source of truth for regulated values in `config/market_rules.yaml`, unless a later primary source supersedes it. How the plan uses it is in `docs/IMPLEMENTATION_PLAN.md` → §3 and Appendix G.

---

## Primary-Source Verification of Indian Capital-Markets Compliance, Microstructure, Transaction Costs, Broker APIs, and Taxation (V01–V35)

As of Saturday, November 28, 2026, all 35 Indian capital-markets compliance, microstructure, cost, broker API, data-vending, calendar, and taxation claims (V01–V35) have been audited against primary statutory and regulatory instruments—SEBI circulars, NSE and BSE circulars, the Finance Act 2026, the Income-tax Act 2025, the Indian Stamp Act 1899 Rules, and official broker documentation, terms of service, and changelogs for Zerodha, Dhan, FYERS, Angel One, Upstox, and Groww. Across the 35 claims, 30 verify directly against primary texts or broker rules (with documented broker-level divergences and Groww API documentation gaps on V03, V04, and V06), 3 (V10, V12, V14) are mid-transition just nine days ahead of SEBI's December 7, 2026 Closing Auction Session (CAS v2.0) overhaul, 1 (V26) is partially verified across four of the six brokers (Dhan and Groww demat debit tariff sheets were unavailable in primary documentation), and 1 (V34) is verified for remaining 2026 and Muhurat dates while NSE's official 2027 holiday calendar remains unpublished as of late November 2026.

Six material 2025–2026 regulatory shifts govern live production trading architectures today. First, SEBI's retail algorithmic trading framework became mandatory across all stock brokers on April 1, 2026, and five days ago (November 23, 2026) BSE Notice 20261123-13 tightened compliance by barring static IP issuance to non-"tech-savvy" retail clients and mandating formal client undertakings waiving Exchange Investor Grievance recourse for strategy logic losses. Second, although CAS v1.0 (15:15–15:35 auction, 15:40 F&O close) is live through Friday, December 4, 2026, SEBI Circular HO/47/11/11(3)2025-MRD-POD2/I/23843/2026 (October 15, 2026) and NSE Circulars NSE/CMTR/77355 / NSE/FAOP/77356 (November 6, 2026)—undergoing Exchange mock testing today, November 28, 2026 (NSE/CMTR/77645)—take effect on Monday, December 7, 2026, restoring 15:30 cash continuous trading, compressing CAS to 15:30–15:40, extending stock derivatives and non-expiring index derivatives to 15:45 IST, halting expiring index derivatives at 15:30 IST, and reverting expiry settlement to the 15:00–15:30 continuous-session VWAP. Third, the pre-open auction session transitioned on September 7, 2026 to a two-stage 09:00–09:05 / 09:05–09:10 window with random closure between 09:08 and 09:10, covering both cash equities and current-month futures.

On the cost and taxation front, the Finance Act, 2026 (NSE/FATAX/73524, effective April 1, 2026) increased Securities Transaction Tax (STT) by 150% on equity futures sales (0.02% to 0.05%), 50% on equity option sales (0.10% to 0.15% of premium), and 20% on exercised options (0.125% to 0.15% of intrinsic value). One month earlier (March 1, 2026), NSE Circular NSE/FA/73061 rolled back Investor Protection Fund Trust (IPFT) contributions to ₹0.01/crore while adding the exact offset to base exchange transaction charges—keeping combined outflows unchanged at 0.00307% (cash), 0.00183% (futures), and 0.03553% (options). Finally, the Income-tax Act, 2025 replaced the 1961 Act on April 1, 2026 for Tax Year 2026–27, preserving substantive speculative versus non-speculative classifications, loss carry-forward durations (4 vs. 8 years), and ₹10 crore digital audit thresholds while renumbering sections and introducing Form 26.

## Master Verification Ledger (V01–V35)

The verification ledger below summarizes the status of all 35 claims as of November 28, 2026, anchoring each finding to its governing statutory or regulatory instrument and effective date.

Claim IDDomain & SubjectStatus (Nov 28, 2026)Primary Authority / CircularEffective DateKey Verified Finding / CaveatV01SEBI Retail Algo Framework & Glide PathVERIFIEDSEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/0000013; CIR/2025/108; CIR/2025/1322025-10-01 (ready); 2026-04-01 (all brokers)Original Aug 1, 2025 go-live extended twice; non-compliant brokers barred from onboarding new retail API clients Jan 5, 2026.V02NSE Implementation Standards, Hosting & UndertakingVERIFIED + UPDATEDNSE/INVG/67858; NSE/INVG/69255; BSE 20261123-132025-05-05 / 2026-04-01 / 2026-11-235-year audit trail; India-hosted broker routing servers; Nov 23 BSE notice mandates tech-savvy undertaking & grievance waiver.V03Static IP Rules (IPv4/v6, Family, VPS, Weekly Limit)VERIFIED (BROKER SPLIT)NSE/INVG/67858 (Para A); SEBI/.../2024/1692026-04-01Primary + optional Secondary; 1 change/calendar week; family sharing allowed; Zerodha/Upstox IPv4+v6; Angel One IPv4 only (per Nov 2026 review); Groww undocumented.V04Read-Only / Market-Data Static IP ExemptionsVERIFIED (5/6 BROKERS)NSE FAQ Q3/Q6 (Nov 3, 2025); Broker API Docs2026-04-01Order ops require static IP; read/data/WS exempt at Zerodha, Dhan, FYERS, Angel One (per Nov 2026 review), Upstox (Analytics Token); Groww undocumented.V0510 OPS Measurement, Generic Algo ID & NNF TagVERIFIEDNSE/INVG/67858; NSE/INVG/69255; NSE FAQ Q7–Q92026-04-01≤10 OPS/exchange/segment on broker calendar clock second; Generic Algo ID 99999; NNF 444444444444 + 13th digit 0/2/4; 1 predefined key.V06Daily 2FA/OAuth & TOTP Login Automation LegalityNUANCED (BROKER SPLIT)CIR/2025/0000013; NSE/INVG/67858; Broker ToS2026-04-01OAuth+2FA & daily logout mandatory; Zerodha & Upstox prohibit login/credential automation; Dhan & Angel One expose official TOTP token APIs; Groww undocumented.V07Market / IOC / SL-M / SL-L Order Rules & MPPVERIFIED (BROKER SPLIT)NSE/MSD/67753 (8.1.1.12, 8.1.2.1); NSE/SURV/740082025-04-29 / 2026-04-01Naked market orders banned across all segments; IOC banned in Commodity algos; Zerodha/Dhan/FYERS/Upstox use MPP; Angel One blocks Market & IOC (per Apr 2026 notice).V08White-Box vs Black-Box, RA & EmpanelmentVERIFIEDCIR/2025/0000013; NSE/INVG/70309; NSE FAQ Q1–Q52026-04-01Broker is principal; black-box needs SEBI RA + research report + exchange empanelment; multi-RA hosting barred (must run on broker server).V09Exchange & Broker Kill-Switch APIsVERIFIEDCIR/2025/0000013; NSE/INVG/67858; Broker Docs2026-04-01Exchange can kill any Algo ID; programmatic kill-switch APIs on DhanHQ, FYERS v3, Upstox v2; Zerodha Console UI only; Angel One none documented.V10CAS Timetable, ±3% Band & Order Carry-ForwardMID-TRANSITION (DEC 7 OVERHAUL)HO/.../2765/2026 (v1); HO/.../23843/2026 (v2); NSE/CMTR/773552026-08-03 (v1); 2026-12-07 (v2); 2027-02-08 (orders)Live until Dec 6: 15:15–15:35 (20 min). From Dec 7, 2026: 15:30–15:40 (10 min), ±3% band, CTS ref VWAP 15:15–15:30; expiry settlement reverts to 30-min CTS VWAP.V11Non-F&O (Non-CAS) Equity CloseVERIFIEDHO/.../2765/2026; HO/.../23843/20262026-08-03 / 2026-12-07Continuous trading stays 09:15–15:30; close = 15:00–15:30 VWAP; post-close 15:50–16:00.V12F&O Close Extension (15:40 → 15:45 + Expiry Split)MID-TRANSITION (DEC 7 OVERHAUL)NSE/FAOP/74467 (74/2026); HO/.../23843/2026; NSE/FAOP/773562026-08-03 (15:40); 2026-12-07 (15:45/15:30)Live until Dec 6: 15:40 all F&O. From Dec 7, 2026: 15:45 for stock F&O & non-expiring index F&O, 15:30 for expiring index F&O on expiry day.V13Pre-Open Timings (Cash & F&O Futures Pre-Open)VERIFIED (REVISED SEP 2026)CIR/2025/79 (F&O); HO/.../2765/2026 Para 5 (Timing)2025-12-06 (F&O); 2026-09-07 (New Timing)Current-month futures (+next-month last 5 days) have pre-open; since Sep 7, 2026: 09:00–09:05 Mkt+Lmt, 09:05–09:10 Lmt-only (random 09:08–09:10), 09:10–09:12 match.V14MIS Auto-Square-Off Times & Charges (6 Brokers)MID-TRANSITION (CAS v1.0 LIVE)Zerodha/Groww Docs; Oct 2026 Broker Audit2026-08-03 (Dec 7 updates pending)CAS stocks 15:05–15:12; Non-CAS 15:10–15:25; F&O 15:20–15:26; Fees ₹0 extra (Angel One) to ₹75+GST (Upstox Std); Groww charges per position.V15Jan 2026 Index Lot Sizes & Revision ScheduleVERIFIEDNSE/FAOP/70616 (176/2025); SEBI/.../2024/001812025-10-28 EOD (Jan 2026 expiries)NIFTY 65, BANKNIFTY 30, FINNIFTY 60, MIDCPNIFTY 120, NIFTYNXT50 25; semi-annual review (BSE SENSEX moves 20→25 Jan 2027).V16₹15 Lakh Min Index Derivative Contract ValueVERIFIEDSEBI/HO/MRD/TPD-1/P/CIR/2024/1322024-11-20Raised index contract size from ₹5–10L to ≥₹15L at introduction; single-stock F&O remains ≥₹5L.V17One Weekly Expiry & Thursday-to-Tuesday ShiftVERIFIEDCIR/2024/132; CIR/2025/76; NSE/FAOP/687472024-11-20 (weekly); 2025-09-01 (Tuesday)Weekly only on NIFTY (NSE Tue) & SENSEX (BSE Thu); NSE contracts expiring Sep 1, 2025+ expire Tuesday (holiday → previous trading day).V18Upfront Premium, Calendar Spread & +2% ELMVERIFIEDSEBI/HO/MRD/TPD-1/P/CIR/2024/132; CIR/2025/792024-11-20 / 2025-02-01 / 2025-04-01+2% expiry-day ELM (Nov 20, 2024); upfront buyer premium & expiry calendar-spread removal (Feb 1, 2025); intraday limits (Apr 1, 2025).V19STT Rates incl. Finance Act 2026 HikeVERIFIEDFinance Act 2026 (Assent Mar 30, 2026); NSE/FATAX/735242026-04-01Futures sell 0.05%; Options sell 0.15% (premium); Options exercised 0.15% (intrinsic); Delivery 0.1% B/S; Intraday 0.025% S.V20NSE Flat Txn Charges & Mar 2026 IPFT Re-SplitVERIFIEDSEBI/.../2024/92; NSE/FA/64323; NSE/FA/730612024-10-01 (flat); 2026-03-01 (IPFT split)Volume slabs abolished Oct 1, 2024; Mar 1, 2026 cut IPFT to ₹0.01/cr & raised base txn identically → combined totals unchanged (0.00307% / 0.00183% / 0.03553%).V21SEBI Turnover FeeVERIFIEDSEBI (Stock Brokers) Regulations Schedule VUnchanged 2024–2026₹10/crore (0.0001%) both sides across Equity/F&O/Currency/Non-Agri (₹1/cr Agri; ₹2.5/cr Debt) + 18% GST.V22Stamp Duty Rates & StatuteVERIFIEDFinance Act 2019; Indian Stamp Rules 2019; S.O. 1226(E)2020-07-01Pan-India uniform buy-side only: Delivery 0.015%, Intraday 0.003%, Futures 0.002%, Options 0.003%, Currency 0.0001%; no GST.V23GST Base, NSE IPFT & Clearing ChargesVERIFIEDNSE/FA/73061; Zerodha & FYERS Fee Schedules2026-03-0118% GST on Brokerage + Txn + IPFT + Clearing + SEBI Fee (excludes STT/Stamp); IPFT ₹0.01/cr on NSE only; FYERS Std passes through F&O CM charges.V24Broker Brokerage, Zerodha ₹40, Upstox ₹10, API FeesVERIFIEDPrimary Broker Pages + Oct–Nov 2026 Tariff AuditsActive Nov 2026Zerodha ₹40 F&O shortfall/debit rule verified; Upstox ₹10/order API promo valid till Dec 31, 2026 (excl. GTT); API fees ₹0–₹500/mo.V25EOD Netting Rules (Intraday vs Delivery Charges)VERIFIEDZerodha Support & Varsity Settlement DocsOngoingExchanges net same-day buy/sell per ISIN at EOD regardless of CNC/MIS tag; same-day CNC round trip taxed as intraday on official Contract Note.V26DP (Depository Participant) Sell ChargesPARTIALLY VERIFIED (4/6 BROKERS)Zerodha & FYERS Schedules; Oct 2026 Tariff AuditActive Nov 2026Sell-side delivery only, per ISIN/day: Zerodha ₹15.34 (incl. GST); FYERS ₹12.50+GST (₹14.75); Angel One & Upstox ₹20+GST (per tracker); Dhan/Groww primary schedules unavailable.V27NSE Tick Size Bands & F&O ApplicabilityVERIFIED (OPTION SUB-₹250 NUANCE)NSE/CMTR/67133; NSE/FAOP/67134; 67135; 703822025-04-15 / 2025-11-03 (reported)6 bands for Cash & Stock Futures (₹0.01–₹5.00); 3 bands for Index Futures (₹0.05/₹0.10/₹0.20); Index Opts ₹0.05; Stock Opts <₹250 reported at ₹0.01 (check live master).V28Daily Price Bands, Dynamic Flexing & NSE File URLVERIFIEDNSE Product Specs; HO/.../23843/2026; sec_list.csvOngoing / 2026-12-07Non-F&O fixed ±2/5/10/20% in nsearchives.nseindia.com/content/equities/sec_list.csv; F&O ±10% dynamic +5% flex after 15-min cool-off (5-min last 30m); suspended in CAS (±3%).V29MIS VaR+ELM Peak Margin Leverage & Margin APIsVERIFIEDSEBI/HO/MRD2/DCAP/CIR/P/2020/127; NCL Master Cir2021-09-01 (Phase 4)100% VaR+ELM upfront with 20% safe-harbor (max 5× MIS leverage); 100% SPAN+Exposure F&O; ≥4 random BOD snapshots; Margin APIs on all 5 major brokers.V30OTR & Excessive Modification Penalties for RetailVERIFIEDNSE/SURV/45016; NSE/SURV/67801; NSE/SURV/740082020-07-14 / 2026-04-30Daily OTR 2p–25p/order above 50:1; monthly symbol ratio >500 (explicitly incl. ±0.75% LTP) → ₹20k after 3 consec. months; no-change mods >10k → ₹20k/day, >50k → halt+₹50k.V31NSE Website Unofficial API Endpoints StatusVERIFIEDnsepython v2.101 rahu.py (Oct 2026); nsearchivesVerified Oct–Nov 2026/api/quote-equity & /api/equity-stockIndices?index=SECURITIES IN F&O retired; /api/NextApi/apiClient/GetQuoteApi active behind Akamai; static CSVs & RSS live.V32NSE Website Terms of Use on ScrapingVERIFIED (PROHIBITED)nseindia.com/static/nse-terms-of-use (Sec 8, 13, 19)OngoingExpressly bans copying, storing in electronic retrieval systems, proxy caching, reverse engineering, or disproportionate load without written permission.V33NSE Data & Analytics Official Feeds & PricingVERIFIEDNSE Domestic Market Data Fee Schedule (Mar 9, 2026)2026-04-01Non-Display CM/F&O L1 ₹23.9L/yr, L2 ₹32.9L/yr, CM TBT ₹51.9L/yr; EOD ₹1L/yr; Corporate Data ₹10.6L/yr (excl. GST); broker APIs viable for personal use only.V34NSE 2026 Remaining, 2026 Muhurat & 2027 Holidays2026 VERIFIED / 2027 UNPUBLISHEDNSE/CMTR/71775; NSE/FAOP/71777; 72260; 769402025-12-12 / 2026-10-19Only Dec 25, 2026 (Christmas) remains in 2026; Muhurat held Sun Nov 8, 2026 (14:05–15:40 IST); no official NSE 2027 circular issued yet (10 dates provisional).V35Income-Tax: Intraday vs F&O, ICAI Turnover, Audit, STTVERIFIED (NEW 2025 ACT)Income-tax Act, 2025; ICAI Guidance Note (Rev 2025/26)2026-04-01 (TY 2026–27)Intraday = speculative (4-yr carry-fwd, Sec 113); F&O = non-speculative (8-yr, Sec 112); ICAI abs P&L sum (option sale prem counted once); ₹10Cr digital audit (Sec 63, Form 26); STT deductible for PGBP (Sec 32(k)), disallowed for CG.

---

## Section A: SEBI Retail Algorithmic Trading Framework (V01–V09)

Between February 2025 and November 2026, SEBI and Indian stock exchanges converted retail API trading from an unregulated perimeter of open APIs into a broker-supervised, traceable, static-IP-locked execution framework. Under the rules now fully in force, every order arriving via a retail broker API is classified as algorithmic, tagged at the exchange gateway, and throttled or registered around a 10 orders-per-second (OPS) threshold.

### V01: SEBI Framework & 2025–2026 Implementation Glide Path

SEBI established the baseline architecture through Circular SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/0000013 dated February 4, 2025 ("Safer participation of retail investors in Algorithmic trading", PDF), originally directing the Broker's Industry Standards Forum (ISF) to formulate implementation standards by April 1, 2025 and setting August 1, 2025 as the go-live date. Because exchange-level operational modalities were published only on July 22, 2025, SEBI granted two sequential extensions: SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/108 dated July 29, 2025 (deferring go-live to October 1, 2025) and SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/132 dated September 30, 2025 (SEBI page) introducing a phased broker glide path.

Under CIR/2025/132, brokers with ready infrastructure went live on October 1, 2025, whereas remaining brokers had to satisfy three milestones: applying to register their API retail algo product and at least one strategy by October 31, 2025 (Milestone 1); completing exchange registration by November 30, 2025 (Milestone 2); and participating in an exchange mock trading session by January 3, 2026 (Milestone 3, reinforced by NSE Circular NSE/INVG/71469, Ref 528/2025, dated November 25, 2025). Brokers failing those milestones were barred from onboarding new retail API algo clients effective January 5, 2026 (Para 5), and full universal compliance became mandatory for every stock broker on April 1, 2026 (Para 8): "W.e.f. April 01, 2026, algo framework specified in circular dated February 04, 2025 along with implementation standards and detailed operational modalities (issued by exchanges) will be applicable for all stock brokers."

### V02: NSE Operational Modalities, Hosting Rules, Audit Trail & November 2026 Enforcement

NSE implemented SEBI's mandate via four circulars and a formal FAQ: NSE/INVG/67858 (Ref 471/2025, May 5, 2025, PDF) establishing ISF implementation standards; NSE/INVG/69255 (Ref 495/2025, July 22, 2025) detailing operational modalities; corrigenda NSE/INVG/69289 (July 24, 2025) and NSE/INVG/70309 (September 19, 2025) refining empanelment criteria; and the NSE Retail Algo FAQ dated November 3, 2025 (PDF). Parallel standards were issued by BSE (Notice 20250506-3, May 6, 2025; Notice 20250922-19, September 22, 2025) and MCX (MCX/CTCL/235/2025, May 6, 2025).

Three structural mandates bind every retail API integration. First, brokers must maintain a 5-year audit trail identifying the actual user and user-ID across all IBT, STWT, Client API, and Vendor API orders (NSE/INVG/67858, Para I(a)). Second, broker servers routing API or Algo Provider orders to the exchange must be physically located in India (NSE/INVG/69255, Section 10.2). Third, NSE FAQ Q5 enforces a bright-line hosting separation: third-party vendor strategies must run inside broker infrastructure ("all the strategies shall be run on the brokers servers. The order messages shall be originated from brokers server"), whereas a "Tech Savvy client is required to host the Algo using a static IP at their end where Algo logic resides instead of hosting the Algo on Trading Member's cloud server." Individual tech-savvy clients are exempt from monthly mandatory mock trading (NSE FAQ Q9), as strategy P&L responsibility rests with the client while pre-trade RMS rests with the Trading Member.

Most recently, BSE Notice 20261123-13 dated November 23, 2026 (PDF) cracked down on static IP misclassification, prohibiting Trading Members and Algo Providers from granting static IP access to retail clients who do not genuinely program their own algorithms. Brokers registering a tech-savvy client must obtain a signed undertaking confirming SEBI tech-savvy eligibility and acknowledging that the client "shall have no recourse to the Investor Grievance mechanism of the Exchange in the event of losses incurred on account of the logic of the ALGO used"—language already codified in DhanHQ's Terms & Conditions (Sections 6.1–6.4). Failure to collect the undertaking exposes Trading Members to escalating penalties (₹5,000 per client, capped at ₹1 lakh on the first instance, +50% on the second, +100% from the third onward) and exposes non-compliant Algo Providers to empanelment suspension or revocation.

### V03: Static IP Rules (IPv4/IPv6, Primary/Secondary, Family Sharing, Cloud/VPS & Weekly Change)

SEBI CIR/2025/0000013 abolished open APIs verbatim, instructing brokers to "not permit open APIs and allow access only through a unique vendor client specific API key and static IP whitelisted by the broker to ensure identification and traceability of the algo provider and the end user (i.e. investor)." Under NSE/INVG/67858, each tech-savvy API client may register one primary static IP plus one optional secondary static IP for connectivity redundancy, and may change mapped IPs at most once per calendar week (Para A.6; extraordinary circumstances require contacting the broker directly).

Static IP mapping is strictly one-to-one per client except for family sharing, which incorporates the definition in SEBI Circular SEBI/HO/MIRSD/MIRSD-PoD1/P/CIR/2024/169 dated December 3, 2024: "In case of individuals, self, spouse, dependent children and dependent parents" (and covers Karta/co-parceners for HUFs, authorized partners for partnerships, trustees/beneficiaries for trusts, and board-authorized signatories for corporates). Sharing requires a written/registered-email request or 2FA validation with the broker. Because NSE/INVG/67858 does not prescribe IPv4 versus IPv6 support or cloud VPS hosting, broker implementations differ meaningfully:

BrokerPrimary + Secondary IPIPv4 / IPv6 SupportWeekly Change RuleCloud VPS / Dedicated VPN Allowed?Family Sharing MechanismZerodha (Kite Connect)1 Primary + 1 Secondary (developer-profile level across all apps)Both IPv4 & IPv6 (must match actual egress protocol)Once per calendar week (instant update)Explicitly permitted (ISP, AWS/GCP, VPN/VPC)Create separate apps mapped to immediate family client IDs under one developer accountDhan (DhanHQ v2)1 Primary + 1 Secondary (Set/Modify/Get IP APIs + Web)IPv4 standard (IPv6 not documented)Once every 7 daysDedicated static IP required (docs reference ISP; dedicated cloud static IP used in practice)Unique IP per individual unless approved under SEBI family ruleFYERS (API v3)App ID mapped to whitelisted static IPNot specified in KB (IPv4 standard)Per exchange rule (1/calendar week)Explicitly permitted (ISP, AWS/GCP, VPN/VPC)Dedicated workflow ("Request a Common Static IP Address for Family Members")Angel One (SmartAPI)1 Primary + 1 Secondary on portal (initially announced up to 5 in Jul 2025; Nov 2026 Indfolio review reports 2)IPv4 only (per Nov 2026 Indfolio review citing forum team)Once per calendar week (per Indfolio review)Permitted via ISP, cloud server, or dedicated—not shared—VPN (per Indfolio review)Written request + 2FA validation for SEBI-defined family (per Indfolio review)Upstox (API v2/v3)1 Primary + 1 Secondary (user-level via PUT /v2/user/ip)Both IPv4 & IPv6 standard notationOnce per calendar week (UDAPI1185); invalidates active access tokensPermitted (dedicated static egress IP)User-level registration; family workflow not separately documented in API specGroww (Trade API)Undocumented in reviewed primary sourcesUndocumentedPer exchange ruleUndocumentedUndocumented

### V04: Read-Only and Market-Data Static IP Exemptions per Broker

NSE FAQ Q3 and Q6 confirm that a client static IP is mandated "only in case of Tech savvy Investor using API for placing orders," while retail traders routing through broker-hosted empanelled vendor platforms inherit the Trading Member's server static IP (NSE FAQ Q10). Across all five brokers with documented API enforcement policies, read-only and market-data endpoints remain exempt from static IP checks, enabling developers to run research, historical downloads, and WebSocket ingestion from dynamic residential connections while isolating order execution on a static-IP host. Zerodha explicitly limits validation to order endpoints ("Only order endpoints are will be validated against the static IP. All other API endpoints — WebSocket data, order book, positions, etc. — remain accessible from any IP"), DhanHQ restricts whitelisting to order placement, modification, cancellation, Super Orders, and Forever Orders while exempting order-detail and trade-detail fetches, and FYERS states that "Static IP validation applies to order requests". On Angel One SmartAPI, a November 2026 technical review by Indfolio reports that static IP checks apply exclusively to place, modify, cancel, and GTT order endpoints while login, quotes, historical candles, positions, and WebSocket feeds operate from any IP. Upstox similarly restricts static IP enforcement to trading/order traffic and provides a dedicated long-lived, read-only Analytics Token for unrestricted market-data access. No publicly indexed primary Groww Trade API documentation specifying read-only static IP scoping was available; traders on Groww should verify read-endpoint behavior directly before separating data and execution hosts.

### V05: 10 OPS Threshold Measurement, Generic Algo ID & NNF Tagging

Under NSE/INVG/67858 (Paras B.2, C.1, F), the Threshold Order Per Second (TOPS) is set at 10 orders per second per exchange/segment, measured strictly against the calendar clock second of the broker server. A tech-savvy retail client trading for self or family below 10 OPS is exempt from individual strategy registration with the exchange, whereas crossing 10 OPS mandates formal exchange registration disclosing client PAN and UCC (NSE/INVG/69255). Brokers must reject unregistered algo orders exceeding 10 OPS and may enforce stricter client-level throttles—for example, Zerodha applies the 10 OPS ceiling across the entire client trading account rather than per segment (counting an Iceberg order as a single order regardless of leg count), while Angel One enforces a combined order ceiling of 9 req/s per Indfolio's November 2026 audit.

Crucially, staying below 10 OPS does not reclassify an API order as non-algorithmic. Under NSE/INVG/69255 and NSE FAQ Q7–Q8, every client API order is legally treated as an algorithmic order, must flow exclusively through one predefined API key reserved for unregistered algos (NSE/INVG/67858), and must carry three broker-populated exchange tags: Generic Algo ID 99999 in the Algo ID field, first 12 digits of the NNF ID = 444444444444 (Client Direct API), and 13th digit of the NNF ID = 0 (Algorithmic Order; or 2 for Algo with SOR, 4 for Inter-Exchange Algo). Manual web (IBT) orders carry 111111111111 and mobile (STWT) orders carry 333333333333, both restricted to Non-Algo 13th-digit values (1).

### V06: Daily 2FA, OAuth-Only Mandate & Legality of TOTP Login Automation

SEBI CIR/2025/0000013 requires brokers to "have OAuth (Open Authentication) based authentication only and all other authentication mechanisms shall be discontinued" and to "authenticate access to API through two factor authentication," while NSE/INVG/67858 (Para A.8) mandates compulsory daily logout before the next trading day begins. Because neither SEBI nor NSE's 2025 circulars explicitly prohibit or authorize client-side TOTP scripting for self-owned accounts, legality in practice is governed by each broker's Terms of Service and supported authentication flows, which split sharply into two camps:

BrokerDaily Token Expiry (IST)Official Auth Mechanism(s)Programmatic / TOTP Login Automation LegalityZerodha (Kite Connect)06:00 IST next dayBrowser OAuth + External TOTP (POST /session/token exchange)Prohibited by ToS: Zerodha ToS bars "scripts, browser extensions, reverse-engineered API calls, or other automated means"; Kite staff confirm "not to automate logins as per the exchange regulations". Manual daily login required.Upstox (API v2/v3)03:30 IST next dayOAuth 2.0 dialog OR semi-auto Access Token Request API; read-only Analytics TokenProhibited for unattended approval: Apps cannot handle user credentials; logins occur solely on upstox.com. Access Token Request API automates the morning prompt, but manual mobile/portal approval is mandatory.FYERS (API v3)06:30 IST dailyOAuth auth-code exchange; continuous refresh tokens discontinued Apr 1, 2026Daily 2FA required: Continuous refresh sessions blocked since April 1, 2026; fresh OAuth + 2FA login required every trading day.Dhan (DhanHQ v2.6)24 hours from generation3-step OAuth consent (API key valid 12 mos) OR POST https://auth.dhan.co/app/generateAccessToken (PIN + RFC 6238 TOTP) & GET /RenewTokenOfficially supported via Dhan endpoint (introduced in v2.5). Compliance caveat: monitor for future exchange audit alignment with SEBI's "OAuth only" rule.Angel One (SmartAPI)00:00 IST (midnight)OAuth publisher-login OR POST .../loginByPassword (client code + PIN + TOTP)Officially supported via SmartAPI endpoint. Compliance caveat: monitor for future exchange enforcement of OAuth-only browser consent.Groww (Trade API)UndocumentedUndocumented in primary sourcesUndocumented; verify Groww API ToS directly before deploying unattended auth.

### V07: Market, IOC, SL-M & SL-L Order Rules Under NSE/MSD/67753 per Broker

Exchange rules strictly bar unprotected ("naked") market orders from algorithmic execution. NSE FAQ Q11 quotes NSE Consolidated Circular NSE/MSD/67753 (Ref 21/2025, dated April 29, 2025) verbatim:

"As per point 8.1.1.12 of NSE circular NSE/MSD/67753 dated April 29, 2025, 'Algo orders with order type as Market Order are not permitted' and as per point 8.1.2.1 of NSE circular NSE/MSD/67753 dated April 29, 2025, 'Immediate Or Cancel (IOC) and Market orders shall not be allowed to be placed using algorithmic trading' in the Commodity segment."

NSE Surveillance Consolidated Circular NSE/SURV/74008 (April 30, 2026, referencing NSE/SURV/55281 of January 17, 2023) reiterates that "trading members should adhere to the Market Price Protection check, by not placing any algorithmic orders on the Exchange as a market order." Because Market Price Protection (MPP) translates a market instruction into a marketable limit order bounded within a percentage collar around LTP prior to exchange transmission, brokers satisfy NSE/MSD/67753 through distinct API contracts effective April 1, 2026:

BrokerMARKET via APISL-M via APILIMIT & SL-L via APIIOC Validity via APIZerodha (Kite Connect)Permitted only with non-zero market_protection (-1 auto or custom %); 0 rejected (requires kiteconnect >= 5.2.x)Permitted only with non-zero market_protectionPermitted natively (market_protection not applicable)Blocked on MCX (use DAY); equity/F&O per segment rulesDhan (DhanHQ v2)Auto-converted server-side to Limit order with MPPAuto-converted to Limit with MPP (including Super Order SL legs)Permitted natively (LIMIT, STOP_LOSS)Documented in Place Order (DAY, IOC), subject to commodity prohibitionFYERS (API v3)type: 2 auto-converted to MPP Limit ordertype: 3 triggers into MPP Limit orderPermitted nativelySubject to segment rulesAngel One (SmartAPI)Prohibited for algo orders (per April 2026 notice reported by Indfolio; must use LIMIT)Use SL-L (STOPLOSS_LIMIT); market algo orders prohibitedPermitted nativelyProhibited for algo orders across API (per April 2026 notice reported by Indfolio)Upstox (API v2/v3)Permitted with market_protection (-1 auto default, 1–25 custom %); 0 rejected (effective Mar 11, 2026)Permitted with market_protection (-1 or 1–25)Permitted natively (market_protection ignored)Subject to exchange segment rules

### V08: White-Box vs. Black-Box Algos, SEBI RA Registration & Exchange Empanelment

Under CIR/2025/0000013, the stock broker acts as principal and every third-party Algo Provider acts strictly as its agent, leaving the broker legally responsible for client grievance redressal and API monitoring. SEBI bifurcates strategies into two classes. White-Box (Execution) Algos (Footnote 5) are "automated trading strategies/systems that execute orders based on fully transparent Algorithms, where the logic, decision making processes and underlying rules are accessible and understandable to users". Third-party white-box vendors must obtain exchange empanelment (NSE/INVG/70309, September 19, 2025; BSE 20250922-19, September 22, 2025)—requiring a 3-year self-declared cyber/adverse technical incident declaration on company letterhead (no auditor certification required per NSE FAQ Q2), half-yearly CERT-In empanelled VAPT and closure (ATR) reports, and ISO certification (provisional empanelment allowed with 3 months to complete ISO per BSE notice)—and have each offered strategy approved by the exchange through the sponsoring broker.

Black-Box Algos (Footnote 6) are "Algos where the user cannot see the internal workings and rationale of the Algo or an Algo where the logic is not known to the user and is not replicable". Providers of black-box algos face four cumulative mandates: they must register with SEBI as a Research Analyst (RA); maintain a detailed research report for every black-box algo and confirm maintenance to the exchanges; register any modification in underlying logic as a fresh algo backed by a fresh research report; and obtain Algo Provider empanelment (NSE FAQ Q4). Because NSE/INVG/69255 (Para 14) requires all vendor strategies to execute inside Trading Member servers, NSE FAQ Q4 confirms that a single Algo Provider cannot host black-box algos belonging to multiple third-party RAs.

### V09: Exchange Kill-Switch Mandate & Programmatic Broker Kill-Switch APIs

SEBI CIR/2025/0000013 (Para IV(a)(iii), Footnote 4) defines the kill switch as "an emergency function and the last level of defence against any Algorithm malfunction. It is expected to automatically trigger a halt on trading activity based on pre-defined conditions," affirming exchange power to terminate orders from any rogue Algo ID (NSE/INVG/67858, Para J.3) and mandating predefined automatic stoppage triggers for runaway or looping algorithms (NSE/INVG/69255, Section 16).

Programmatic client-triggered kill-switch APIs exist at three of the five major API brokers as of November 2026. DhanHQ v2 exposes POST https://api.dhan.co/v2/killswitch?killSwitchStatus=ACTIVATE|DEACTIVATE and GET /v2/killswitch (requiring zero open positions and zero pending orders prior to activation), augmented by an automated P&L-Based Exit endpoint (POST /v2/pnlExit with enableKillSwitch: true) and a single-call Exit All API. FYERS v3 offers POST /api/v3/killswitch/activate and GET /api/v3/killswitch/status, requiring open positions closed and pending orders cancelled first; once triggered, it blocks new positions across API, Web, and App (preserving pending GTTs) and automatically resets the next trading day. Upstox v2 provides segment-granular control via POST https://api.upstox.com/v2/user/kill-switch and GET /v2/user/kill-switch (for segments such as NSE_EQ, BSE_FO, MCX_FO), requiring open positions closed beforehand, auto-cancelling pending orders in the disabled segment, enforcing a 12-hour cooling-off period before re-enabling, and requiring access token regeneration for the kill switch to take effect. Conversely, Zerodha exposes its Kill Switch exclusively inside its Console web UI (no public Kite Connect REST endpoint), and Angel One SmartAPI documents no programmatic kill-switch endpoint; systematic engines on either broker must therefore pair an internal software circuit breaker with an automated cancel-all-and-flatten routine.

---

## Section B: NSE Closing Auction Session (CAS) & Market Timings (V10–V14)

End-of-day market microstructure is in active transition as of November 28, 2026. Production trading engines must support a date-gated dual timetable: the CAS v1.0 schedule introduced on August 3, 2026 governs trading through Friday, December 4, 2026, after which the CAS v2.0 overhaul takes effect on Monday, December 7, 2026 (followed by a secondary pending-order transition on February 8, 2027).

### V10: Closing Auction Session (CAS) — August 3, 2026 Baseline vs. December 7, 2026 Overhaul

Regime 1 — CAS v1.0 (Active August 3 – December 6, 2026): SEBI established CAS via Circular HO/47/11/11(3)2025-MRD-POD2/I/2765/2026 dated January 16, 2026 (PDF), operationalized by NSE via NSE/CMTR/72394 (January 19, 2026), NSE/CMTR/73362 (March 18, 2026), NSE/CMTR/74466 (May 29, 2026), NSE/FAOP/74467 (Ref 74/2026, May 29, 2026), and go-live circular NSE/CMTR/75479 (July 30, 2026). Phase 1 covers all cash-segment equities on which derivatives contracts trade on any exchange (all NIFTY 50 constituents are CAS-eligible). Under CAS v1.0, continuous trading stops at 15:15 IST, followed by a 20-minute CAS (15:15–15:35): 15:15–15:20 reference-price calculation (15:00–15:15 VWAP) and transition; 15:20–15:25 limit and market order entry, modification, and cancellation; 15:25–15:30 limit-only entry/mod/cancel (market orders locked; system-driven random closure between 15:28 and 15:30); 15:30–15:35 order matching and trade confirmation; 15:35–15:50 buffer; and 15:50–16:00 post-close.

Regime 2 — CAS v2.0 (Effective Monday, December 7, 2026; Order Carryover February 8, 2027): After thin opening-month participation—market coverage citing Goldman Sachs reported day-one median auction volume of 1.7% of daily turnover versus 16.3% a month earlier, alongside Bloomberg-cited drops of 18% in BSE weekly-expiry premium turnover and 20% in contract volumes—and following a September 12, 2026 consultation paper, SEBI overhauled CAS via Circular HO/47/11/11(3)2025-MRD-POD2/I/23843/2026 dated October 15, 2026 (PDF). NSE issued implementing circulars NSE/CMTR/77355 (Cash) and NSE/FAOP/77356 (F&O) on November 6, 2026, with live Exchange mock validation on November 28, 2026 (NSE/CMTR/77645, November 27, 2026).

ParameterCAS v1.0 (Live Aug 3 – Dec 6, 2026)CAS v2.0 (Effective Dec 7, 2026)CTS End Time (CAS / F&O Stocks)15:15 IST15:30 IST (aligned with non-CAS cash stocks)CAS Reference Price WindowVWAP of 15:00–15:15 (fallback: day LTP → prev close)VWAP of 15:15–15:30 (last 15 min of CTS; same fallbacks)Session 1: Transition / Ref Price15:15–15:20 (5 min)15:30–15:31 (1 min)Session 2: Limit + Market Entry/Mod/Cancel15:20–15:25 (5 min)15:31–15:36 (5 min)Session 3: Limit-Only + Random Close15:25–15:30 (random close 15:28–15:30)15:36–15:40 (random close 15:38–15:40)Order Matching & Confirmation15:30–15:35 (5 min)15:40–15:45 (begins immediately after random close)Buffer & Post-Close Session15:35–15:50 buffer; 15:50–16:00 post-close15:45–15:50 buffer; 15:50–16:00 post-closeCAS Price Band & Futures Alignment±3% from Reference Price (Stock futures flexing off 15:15–15:40)±3% from Reference Price (Stock futures flexing off 15:30–15:45)Order Types & Carry-ForwardLimit & Market only (no SL, no Iceberg). Unexecuted CTS limit orders within ±3% carry over; SL & Iceberg cancelled.New SL & Iceberg banned. From Feb 8, 2027 (Para 4.8): pending CTS Iceberg orders within ±3% carry over as fully disclosed limit orders unless opted out (lower time priority than regular carried-over CTS limits).Expiring Derivatives SettlementOfficial CAS closing priceDecoupled from CAS: Reverts to 15:00–15:30 CTS 30-min VWAP (constituent VWAP for indices; cross-exchange stock VWAP for stock F&O).

Under both regimes, equilibrium price discovery maximizes executable volume (tie-breakers: minimum absolute imbalance → closest to reference price → reference price itself; fallback to reference price if undiscovered), and market orders execute ahead of limit orders (Market–Market time priority → Residual Market–Limit price-time → Limit–Limit price-time). Carried-over CTS limit orders retain higher time priority than new CAS limit orders and avoid fresh order-level CAS margins unless modified during CAS. Per NSE's NSE/CMTR/77355 operational rules (as reported by Livemint) and NSE/CMTR/74466, CAS is skipped on the ex-date of a scheme of arrangement for an eligible security and whenever an index circuit breaker halts the market early.

### V11: Non-F&O (Non-CAS) Equity Cash Close

Continuous trading for non-CAS cash stocks (equities without derivatives contracts on any exchange) was untouched on August 3, 2026 and remains 09:15–15:30 IST after December 7, 2026. Their official closing price continues to be the 30-minute VWAP from 15:00 to 15:30 IST (or day LTP if untraded in the final half hour), with only their post-close trading window shifted to 15:50–16:00 IST to stay synchronized with CAS.

### V12: Equity Derivatives (F&O) Closing Extension — 15:40 Today, 15:45 / 15:30 on December 7

Effective August 3, 2026, NSE Circular NSE/FAOP/74467 (Ref 74/2026, May 29, 2026, PDF) extended Equity Derivatives normal market close from 15:30 to 15:40 IST, sliding the daily closing-price VWAP window to 15:10–15:40 while retaining the 16:15 IST trade-modification cutoff. At the start of CAS, NEAT terminals broadcast verbatim: "The operating price range for Stock future contracts is being revised. All outstanding orders outside the revised price range shall be cancelled by the Exchange as per extant rules."

Effective Monday, December 7, 2026, SEBI Circular HO/47/11/11(3)2025-MRD-POD2/I/23843/2026 (Paras 4.2.4–4.2.5) and NSE/FAOP/77356 split F&O closing hours into a two-tier rule that every options execution engine must handle explicitly:

"4.2.4. Trading in index derivatives contracts shall continue until 3:45 p.m. on all trading days, except on expiry days when trading in expiring index derivatives contracts shall cease at 3:30 p.m."
"4.2.5. Trading in stock derivatives contracts shall continue until 3:45 p.m. on all trading days, including on expiry days."

Daily closing prices for non-expiring derivatives shift their 30-minute VWAP window to 15:15–15:45 IST, whereas final settlement of expiring index and stock contracts reverts to the 15:00–15:30 IST continuous-session cash VWAP—creating an intentional separation between the official cash closing price (discovered in CAS) and the derivatives expiry settlement price.

### V13: Pre-Open Session Timings (Cash & F&O Futures — Revised September 7, 2026)

Two sequential reforms invalidated legacy 09:00–09:08 / cash-only pre-open logic. First, under SEBI Circular SEBI/HO/MRD/TPD-1/P/CIR/2025/79 dated May 29, 2025 (Para 5.6 & Para 6, PDF), NSE extended the pre-open auction session effective December 6, 2025 to current-month single-stock and index futures contracts, and extended it during the last five trading days before current-month expiry to next-month futures contracts to facilitate rollover price discovery (index and stock options remain excluded).

Second, Para 5 and Para 6.2 of SEBI Circular HO/47/11/11(3)2025-MRD-POD2/I/2765/2026 (January 16, 2026) overhauled the 15-minute Pre-Open Auction timetable for both Cash and F&O Futures effective September 7, 2026 (confirmed by NSE's updated Equity Derivatives Pre-Open specifications dated September 4, 2026, NSE page):

Pre-Open Window (IST)Permitted Activity & Constraints (Effective Sep 7, 2026)09:00 – 09:05Order entry, modification, and cancellation for both limit and market orders (NSE F&O pre-open rules permit algo market orders during this initial 5-minute window; iceberg and stop-loss orders prohibited).09:05 – 09:10Order entry, modification, and cancellation for limit orders only; market orders locked (new market orders rejected with "Market orders are currently not allowed"). System-driven random closure occurs between 09:08 and 09:10 IST (replacing the prior 09:07–09:08 window).09:10 – 09:12Order matching and trade confirmation; market orders receive priority over limit orders at the equilibrium price.09:12 – 09:15Buffer and transition to CTS; unmatched limit orders carry into normal trading with original timestamps, while unmatched market orders convert to limit orders at the discovered equilibrium price.

### V14: MIS Intraday Auto-Square-Off Timings & Charges Across All 6 Brokers

Under the active CAS v1.0 schedule (August 3 – December 6, 2026), brokers moved MIS auto-square-off cutoffs for CAS-eligible (F&O) cash stocks forward to 15:05–15:12 IST so intraday positions close before the 15:15 continuous-session halt. With continuous trading for CAS stocks reverting to 15:30 on December 7, 2026, brokers are expected to revise CAS-stock MIS square-off cutoffs back toward 15:20–15:25 (ICICI Direct has already published 15:25 for December 7, while FYERS noted broker-specific square-off adjustments will be communicated separately). In the matrix below, Zerodha and Groww figures derive directly from official broker pages, while Dhan, Upstox, FYERS, and Angel One cutoffs and fees are drawn from an October 13, 2026 multi-broker tariff audit by OneTradeJournal citing official broker pages (cross-checked against FYERS's primary charges list for its ₹50 + GST fee).

BrokerCAS (F&O) Stocks MIS Cut-off (Live Nov 2026)Non-CAS Stocks MIS Cut-offF&O MIS Cut-offAuto-Square-Off Fee (Pre-GST)Total incl. 18% GSTBilling Basis & Operational NotesZerodha15:12 IST15:25 IST15:26 IST₹50 + GST₹59.00Per order; slices max 30,000 shares (or NSE F&O freeze qty) per order, charging ₹59 on each slice.Dhan15:10 IST15:10 IST (older page: 15:20)15:25 IST₹20 + GST₹23.60Per order.FYERS15:05 IST (only CNC after 15:05)15:20 IST15:25 IST (may extend to 15:30)₹50 + GST (Admin sq-off)₹59.00Per executed order.Angel One15:10 IST (support page: 15:15; Robo/BO 15:05)15:10–15:15 IST (pages differ)15:20 ISTNormal brokerage onlyNo extra penaltyPer order; zero punitive RMS surcharge.Upstox15:10 IST (new MIS stops 15:09; shifted +5m Sep 11, 2026)15:25 IST (new MIS stops 15:22)15:25 IST (new MIS stops 15:24)₹75 + GST (Plus: ₹50 + GST)₹88.50 (Plus: ₹59.00)Per order; highest standard RMS penalty among the six brokers.Groww15:05 IST15:20 IST15:20 IST₹50 + GST₹59.00Per position (unlike the other five per-order brokers).

---

## Section C: Equity Derivatives Structural Rules (V15–V18)

SEBI's six-pillar derivatives overhaul (SEBI/HO/MRD/TPD-1/P/CIR/2024/132) and May 2025 expiry-day and risk-metric circulars (CIR/2025/76 and CIR/2025/79) substantially reshaped contract multipliers, weekly expiry availability, and intraday margin requirements across 2024–2026.

### V15: January 2026 Index Lot Sizes & Half-Yearly Revision Schedule

Under SEBI's periodic lot-size review guidelines (SEBI/HO/MRD-PoD2/CIR/P/2024/00181 dated December 30, 2024, which govern semi-annual recalibrations using the preceding one-month average underlying close), NSE issued NSE/FAOP/70616 (Ref 176/2025, dated October 3, 2025, PDF) reducing lot sizes across four headline indices to re-center contract values following index rallies.

Underlying IndexSymbolPre-Jan 2026 LotVerified Active Lot (Nov 28, 2026)Last Expiry at Old LotFirst Expiry at Revised LotQuarterly / Half-Yearly SwitchNifty 50NIFTY75652025-12-23 (W) / 2025-12-30 (M)2026-01-06 (W) / 2026-01-27 (M)2025-12-30 EODNifty BankBANKNIFTY35302025-12-30 (M)2026-01-27 (M)2025-12-30 EODNifty Financial ServicesFINNIFTY65602025-12-30 (M)2026-01-27 (M)N/A (Monthly)Nifty Midcap SelectMIDCPNIFTY1401202025-12-30 (M)2026-01-27 (M)N/A (Monthly)Nifty Next 50NIFTYNXT502525 (Unchanged)———BSE Sensex (cross-venue ref)SENSEX2020 (Nov–Dec 2026) → 25 (Jan 2027+)Dec 2026 expiriesJan 2027 expiries (BSE 20260930-58)Effective Oct 30, 2026

NSE/FAOP/70616 became effective on October 28, 2025 EOD for newly generated January 2026+ expiries, while existing quarterly and half-yearly contracts (March 2026 onward) switched on December 30, 2025 EOD (suspending day spread books across mismatched Nov/Dec 2025–Jan/Feb 2026 combinations). A subsequent September 30, 2026 NSE review adjusted lot sizes on 36 single-stock derivatives without altering NSE index lots. Systematic strategies should ingest daily lot sizes dynamically from NSE_FO_contract_ddmmyyyy.csv.gz or fo_mktlots.csv rather than relying on static constants.

### V16: ₹15 Lakh Minimum Contract Value for Index Derivatives

Under SEBI Circular SEBI/HO/MRD/TPD-1/P/CIR/2024/132 dated October 1, 2024 ("Measures to Strengthen Equity Index Derivatives Framework for Increased Investor Protection and Market Stability", SEBI page), the minimum contract size for index derivatives at introduction increased from ₹5–10 lakh (the 2015 standard) to ₹15 lakh (targeting a ₹15–20 lakh corridor), effective November 20, 2024. Single-stock futures and options continue under the separate ₹5 lakh minimum contract value floor at introduction (NSE F&O Consolidated Circular, April 28, 2026).

### V17: One Weekly Expiry per Exchange & Thursday-to-Tuesday Shift

Weekly expiry rationalization unfolded in two phases. Effective November 20, 2024, SEBI/HO/MRD/TPD-1/P/CIR/2024/132 and NSE/FAOP/64506 restricted each exchange to one benchmark index with weekly expiries—NSE retained weekly options solely on NIFTY 50 (discontinuing weekly BANKNIFTY, FINNIFTY, MIDCPNIFTY, and NIFTYNXT50), while BSE retained weekly options solely on SENSEX (discontinuing weekly BANKEX and halting new weekly Sensex futures from July 1, 2025).

Next, SEBI Circular SEBI/HO/MRD/TPD-1/P/CIR/2025/76 ("Measures for Enhancing Trading Convenience and Strengthening Risk Monitoring in Equity Derivatives", dated May 26, 2025) mandated that "Expiries of all equity derivatives contracts of an exchange will be uniformly limited to either Tuesday or Thursday". NSE designated Tuesday via NSE/FAOP/68685 (June 23, 2025), partially modified by NSE/FAOP/68747 (Ref 111/2025, June 25, 2025, PDF), while BSE designated Thursday (BSE Notice 20250623-59). Newly generated NSE contracts expiring on or after September 1, 2025 carried Tuesday expiries from June 26, 2025 EOD, existing long-dated NIFTY and BANKNIFTY contracts (September 2025+) were realigned on July 31, 2025 EOD, and the first Tuesday weekly expiry settled on September 2, 2025. Whenever Tuesday falls on a trading holiday, expiry shifts backward to the previous trading day (for instance, Tuesday, November 24, 2026 Prakash Gurpurb shifted expiry to Monday, November 23, 2026).

### V18: Upfront Option Premium, Calendar-Spread Removal, Extra 2% ELM & Intraday Position Limits

All four margin and position-limit controls in SEBI/HO/MRD/TPD-1/P/CIR/2024/132 are fully active. Effective November 20, 2024 (Para 5.6), clearing corporations levy an additional 2% Extreme Loss Margin (ELM) on all short index option contracts on expiry day to cover tail risk. Effective February 1, 2025, Trading and Clearing Members must collect 100% of option premium upfront from option buyers (Para 5.1: "mandate collection of options premium upfront from option buyers by the Trading Member (TM)/ Clearing Member (CM)") and calendar spread margin offsets are removed on expiry day for contracts expiring that day (Para 5.2). Effective April 1, 2025 (Para 5.3), exchanges instituted at least four random intraday snapshots of index position limits with EOD-equivalent breach penalties. SEBI Circular SEBI/HO/MRD/TPD-1/P/CIR/2025/79 (May 29, 2025) layered delta-based Future-Equivalent (FutEq) OI limits on index options (₹1,500 crore net and ₹10,000 crore gross long or short; glide path July 1 – December 5, 2025, full implementation December 6, 2025) alongside 4-snapshot intraday MWPL monitoring for single stocks from November 3, 2025.

---

## Section D: Transaction Costs & Broker Fee Schedules (V19–V26)

Between October 2024 and April 2026, Indian F&O execution costs became overwhelmingly dominated by statutory taxation rather than broker commission. Even at zero-brokerage brokers, non-negotiable statutory and exchange levies account for 68%–100% of total round-trip friction on active futures and options strategies.

### V19: Securities Transaction Tax (STT) — 2024–2026 Change History & Finance Act 2026

Parliament raised derivative STT twice in 18 months: first via the Finance (No. 2) Act, 2024 (Presidential assent August 16, 2024; NSE/FATAX/63809, September 9, 2024; effective October 1, 2024) and again via the Finance Act, 2026 (Presidential assent March 30, 2026; NSE Circular NSE/FATAX/73524, Ref 02/2026, dated March 31, 2026, PDF; effective April 1, 2026):

Taxable Securities TransactionPre-Oct 1, 2024Oct 1, 2024 – Mar 31, 2026Effective Apr 1, 2026 (Live)Base & Payable ByEquity Delivery (Buy & Sell)0.10%0.10%0.10% (No Change)Traded value; Purchaser & SellerEquity-Oriented Fund Unit (Delivery Sell)0.001%0.001%0.001% (No Change)Traded value; SellerEquity Intraday (Non-Delivery Sell)0.025%0.025%0.025% (No Change)Traded value; SellerEquity Futures (Sale)0.0125%0.02%0.05% (+150% vs 2025)Traded price; SellerEquity Options (Sale)0.0625%0.10%0.15% (+50% vs 2025)Option premium; SellerEquity Options (Exercised ITM)0.125%0.125%0.15% (+20% vs 2025)Intrinsic value; Purchaser

### V20: NSE Transaction Charges — True-to-Label Flat Rates & March 1, 2026 IPFT Re-Split

SEBI's "True-to-Label" Circular SEBI/HO/MRD/TPD-1/P/CIR/2024/92 dated July 1, 2024 directed all Market Infrastructure Institutions to abolish volume-based turnover slabs and charge uniform flat rates to all members effective October 1, 2024, implemented by NSE via NSE/FA/64323 dated September 27, 2024 (BSE: 20240927-37; MCX: MCX/F&A/631/2024).

On February 27, 2026, NSE issued NSE/FA/73061 (Ref 1, effective March 1, 2026, PDF), rolling back the April 2023 IPFT corpus surcharge (NSE/FA/56129) to ₹0.01/crore while adding the exact difference to base exchange transaction charges: "since the corpus NSE IPFT has been replenished and is currently adequate, the Exchange has now decided to roll back the increase made in the Trading Member's contributions towards NSE IPFT at the level levied prior to April 1, 2023 and revised the transaction charges accordingly, thereby ensuring no impact in the overall outflow of the Trading Members."

NSE Segment (Per Crore, Each Side)Oct 1, 2024 – Feb 28, 2026 (Txn + IPFT)Effective Mar 1, 2026 (Txn + IPFT)Combined Outflow (Unchanged Since Oct 2024)BSE Flat Benchmark (No IPFT)Cash Market (Equity)₹297.00 + ₹10.00₹306.99 + ₹0.01 (0.0030699% + 0.0000001%)₹307/cr (0.00307%)0.00375%Equity Futures₹173.00 + ₹10.00₹182.99 + ₹0.01 (0.0018299% + 0.0000001%)₹183/cr (0.00183%)0.00000% (Nil)Equity Options (on Premium)₹3,503.00 + ₹50.00₹3,552.99 + ₹0.01 (0.0355299% + 0.0000001%)₹3,553/cr (0.03553%)Sensex/Bankex 0.0325%; Stock/Sensex50 0.005%Currency Futures / Options₹35/cr (0.00035%) / ₹3,110/cr (0.0311%)Unchanged (NSE/FA/73061 covers CM & Equity F&O) + IPFT ₹0.05/L (Fut) / ₹2/L (Opt)0.00035% + IPFT / 0.0311% + IPFT0.00045% / 0.001%

### V21 & V22: SEBI Turnover Fee & Uniform Pan-India Stamp Duty

The SEBI Turnover Fee (V21) has remained unchanged throughout 2024–2026 at ₹10 per crore (0.0001%) on both buy and sell turnover across Equity, Equity F&O (on premium for options), Currency, and Non-Agri Commodities (₹1/crore on Agri commodities; ₹2.5/crore on debt securities), plus 18% GST.

Stamp Duty (V22) was harmonized across all Indian states under Part I, Chapter IV of the Finance Act, 2019 amending the Indian Stamp Act, 1899 and the Indian Stamp (Collection of Stamp-Duty through Stock Exchanges, Clearing Corporations and Depositories) Rules, 2019, effective July 1, 2020 (following deferrals from January 9 to April 1 to July 1, 2020 via S.O. 4419(E), S.O. 115(E), and S.O. 1226(E)). Levied exclusively on the buy leg with no GST, statutory rates remain unchanged in 2024–2026: 0.015% (₹1,500/cr) on Equity Delivery, 0.003% (₹300/cr) on Equity Intraday (non-delivery), 0.002% (₹200/cr) on Equity and Commodity Futures, 0.003% (₹300/cr) on Equity and Commodity Options (premium), and 0.0001% (₹10/cr) on Currency and Interest Rate Derivatives.

### V23: GST Base, IPFT, Clearing Charges & Exact Post-April 2026 Worked Verification

GST at 18% applies strictly to service-charge lines—Brokerage + Exchange Transaction Charges + NSE IPFT + Clearing Member Charges + SEBI Turnover Fee—and never to STT or Stamp Duty. (A single FYERS support KB article inadvertently omits SEBI fees in its prose description of GST, whereas FYERS's official charges page, Zerodha's charges schedule, and live contract-note arithmetic confirm SEBI Turnover Fee is inside the 18% GST base.) On Clearing Member (CM) charges, Zerodha, Dhan, Angel One, Upstox, and Groww levy no separate clearing fee to retail clients, whereas FYERS Standard passes through F&O clearing charges bundled under "Transaction Charges" on contract notes (an October 2026 OneTradeJournal benchmark quantified this at +₹410.22 extra on a standardized 200-order monthly F&O basket versus ₹20/order peers).

Reconciling exact post-April 1, 2026 formulas against Zerodha's live calculator verifies all rate components to the paisa. On an intraday equity round trip (Buy 1,000 @ ₹400, Sell 1,000 @ ₹440; ₹8.4 lakh turnover), Brokerage (₹40.00) + STT (₹110.00) + NSE Txn & IPFT (₹25.79) + SEBI (₹0.84) + Stamp (₹12.00) + 18% GST on ₹66.63 (₹11.99) equals ₹200.62, matching Zerodha's live calculator exactly; on a flat ₹5,00,000 intraday round trip (₹10 lakh turnover), total friction is ₹224.61 (0.0449% one-side / 4.5 bps), rising to 0.0827% (₹82.68) at a ₹1,00,000 position because the ₹40 brokerage cap dominates small sizes. On 1 lot of NIFTY Futures (65 qty @ ₹25,000 = ₹16,25,000/side; ₹32.5 lakh total turnover), Brokerage (₹40.00) + STT (₹812.50, up from ₹325 before April 1, 2026) + NSE Txn & IPFT (₹59.48) + SEBI (₹3.25) + Stamp (₹32.50) + GST (₹18.49) equals ₹966.22 (14.86 NIFTY points or 0.0595% one-side), with STT alone accounting for 84.1% of total round-trip cost. On 2 lots of NIFTY Options (130 qty @ ₹90 = ₹11,700/side; ₹23,400 total premium), statutory friction is ₹27.73 (STT ₹17.55 + NSE ₹8.31 + SEBI ₹0.02 + GST ₹1.50 + Stamp ₹0.35), bringing total round-trip cost to ₹74.93 (0.58 index points) at ₹20/order brokerage or ₹51.33 (0.39 points) under Upstox's ₹10/order API promo.

### V24, V25 & V26: Broker Brokerage, Special Rules, API Fees, EOD Netting & DP Charges

In the table below, Zerodha, FYERS, Upstox's ₹10 API promotion, and Groww's ₹499/month API subscription derive directly from primary broker pages; Dhan's ₹499+GST/30-day Data API fee derives from KnowYourBrokerage's October 11, 2026 verification of Dhan's pricing; and standard retail brokerage/DP schedules for Dhan, Angel One, Upstox, and Groww draw on October–November 2026 third-party tariff audits (OneTradeJournal and T7Wealth) citing official broker pricing pages.

BrokerEquity DeliveryEquity IntradayEquity FuturesEquity OptionsAPI Subscription FeeSpecial Rules / Promos (Verified Nov 2026)DP Debit Charge (Delivery Sell / ISIN / Day)Zerodha₹0 (retail individual)min(0.03%, ₹20)min(0.03%, ₹20)₹20 flatPersonal: ₹0 (no data/WS); Connect: ₹500/mo (cut from ₹2,000 in May 2025)₹40/order F&O Shortfall Rule (VERIFIED): If account has negative balance OR >₹5L 50:50 cash-collateral shortfall, F&O brokerage doubles to ₹40/order (omitted from Virtual Contract Note); 0.05%/day debit interest.₹15.34 incl. GST (₹3.50 CDSL + ₹9.50 Zerodha + ₹2.34 GST)Dhan₹0min(0.03%, ₹20)₹20 flat₹20 flatTrading API: ₹0; Data API: ₹499 + GST / 30 days (auto-debit, per KYB audit)₹0 Demat AMC for individuals & HUFs.Primary DP tariff unavailable in reviewed sources (15-broker audit range: ₹9–₹20 + GST)FYERSmin(0.3%, ₹20) (Prime: ₹15) — not ₹0min(0.03%, ₹20) (Prime: ₹15)min(0.03%, ₹20) (Prime: ₹15)₹20 (Prime: ₹15)Standard v3: ₹0; Prime API limits bundled in FYERS Prime (₹499/mo or ₹4,990/yr + GST)FYERS Prime lowers brokerage to ₹15/order (breakeven ~100 orders/mo) + 12.49% flat MTF; Standard passes through F&O CM charges.₹12.50 + GST = ₹14.75 (₹3.50 CDSL + ₹9.00 FYERS + GST)Angel Onemin(0.1%, ₹20) (min ₹5)min(0.1% or 0.03%, ₹20) (third-party pages vary; confirm live tariff)min(0.05%, ₹20) / ₹20₹20 flatSmartAPI: ₹0 (incl. WS & historical data, per Indfolio)Free AMC year 1, then ₹60+GST/quarter (non-BSDA); ₹0 auto-square-off penalty.₹20 + GST = ₹23.60 (per Oct 2026 OneTradeJournal audit)Upstoxmin(0.1%, ₹20) / ₹20min(0.1%, ₹20)min(0.05%, ₹20)₹20 flat (Plus: up to ₹30)Trading + Data APIs: ₹0 (Plus plan unlocks 5 WS + D30)₹10/order API Promo (VERIFIED): "Build & execute setups at ₹10/order — Valid till 31st Dec 2026. Offer not applicable on GTT orders."₹20 + GST = ₹23.60 (per Oct 2026 OneTradeJournal audit)Growwmin(0.1%, ₹20) (min ₹5)min(0.1%, ₹20) (min ₹5)₹20 flat₹20 flatGroww Trade API: ₹499 + taxes/mo (trading + market data)₹0 Demat AMC.Primary DP tariff unavailable in reviewed sources (15-broker audit range: ₹9–₹20 + GST)

EOD Netting Rules (V25): Indian stock exchanges settle equity cash positions via End-of-Day (EOD) Netting per ISIN regardless of whether trades were entered as MIS or CNC or their intraday chronological order. Buying and selling identical shares on the same day using CNC nets out as an intraday transaction, causing the official Contract Note to apply intraday STT (0.025% sell) and intraday stamp duty (0.003% buy)—even though Zerodha's intraday Virtual Contract Note initially displays delivery charges until the offsetting leg executes. Similarly, selling existing demat holdings and repurchasing the same quantity intraday nets out intraday rather than triggering a delivery debit (and incurs no DP charge), whereas an unclosed intraday short sale triggers a short-delivery auction on T+1 (auction closeout up to 20% above T+1 close plus 0.05%/day exchange penalty).

---

## Section E: Market Microstructure, Margins & OTR Surveillance (V27–V30)

### V27: NSE Tick Size Bands & F&O Applicability

Effective April 15, 2025 (first revised April 11, 2025 EOD from March 28, 2025 closes), NSE restructured minimum price steps across three companion circulars dated March 13, 2025—NSE/CMTR/67133 (Capital Market), NSE/FAOP/67134 (Ref 38/2025, Stock Futures, PDF), and NSE/FAOP/67135 (Index Futures, circular number reported by OneTradeJournal and confirmed via Zerodha's bulletin table).

Segment / InstrumentPrice / Index Level BandVerified Tick Size (Nov 2026)Review Cadence & NotesCash Equities (CM) & Stock Futures (ETFs excluded)< ₹250₹0.01Monthly review on last trading day of month; applies across Near/Mid/Far expiries for next month.Cash Equities (CM) & Stock Futures₹250 to ₹1,000₹0.05Unchanged from prior regime.Cash Equities (CM) & Stock Futures> ₹1,000 to ₹5,000₹0.10Raised from ₹0.05 on Apr 15, 2025.Cash Equities (CM) & Stock Futures> ₹5,000 to ₹10,000₹0.50Raised from ₹0.05 on Apr 15, 2025.Cash Equities (CM) & Stock Futures> ₹10,000 to ₹20,000₹1.00Raised from ₹0.05 on Apr 15, 2025.Cash Equities (CM) & Stock Futures> ₹20,000₹5.00Raised from ₹0.05 on Apr 15, 2025.Index Futures (NSE/FAOP/67135)0 to 15,000₹0.05Monthly review based on underlying close.Index Futures> 15,000 to 30,000₹0.10Applies to NIFTY (~25,500; ₹6.50/tick per 65-qty lot).Index Futures> 30,000₹0.20Applies to BANKNIFTY (>50,000).Index OptionsAll strikes / levels₹0.05Uniform 5 paise across all index options.Stock Options (see discrepancy note)Underlying < ₹250 / ≥ ₹250₹0.01 (reported) / ₹0.05See verification note below.

Verification nuance on Stock Options & Block Deals: While NSE's April 28, 2026 F&O Consolidated Circular retains the baseline statement that "The Options contracts on Index and Stock derivatives contracts shall be Rs 0.05 or 5 paisa", a November 2026 update by Marketcalls reports that NSE reduced stock-option tick sizes to ₹0.01 for underlyings below ₹250 effective November 3, 2025 (NSE/FAOP/70382), and aligned block-deal (BL/TL series) tick sizes effective October 12, 2026 (NSE Circular 131/2026). Because tick sizes reset monthly off the prior month-end close rather than live LTP—and because contract-level overrides occur—execution engines should never infer tick sizes from spot prices and must always parse the daily tick_size field from NSE_FO_contract_ddmmyyyy.csv.gz or the broker's morning instrument master (noting that Angel One's JSON multiplies tick sizes by 100).

### V28: Daily Price Bands, Dynamic Flexing & Official File URLs

Non-F&O cash stocks operate under fixed daily circuit limits (±2%, ±5%, ±10%, or ±20%), published daily by NSE at https://nsearchives.nseindia.com/content/equities/sec_list.csv and surfaced in broker feeds such as Kite Connect /quote (lower_circuit_limit/upper_circuit_limit) and FYERS Symbol Master (lowerPrice/upperPrice). F&O-eligible stocks and stock futures carry no fixed daily circuit filter during continuous trading; instead, NSE applies an initial ±10% dynamic operating band that flexes in 5% increments in the trend direction after a 15-minute cooling-off period (shortened to 5 minutes in the final 30 minutes of trading) in cross-exchange coordination. Crucially, dynamic flexing is disabled during the CAS and extended F&O window (15:15–15:40 until Dec 6; 15:30–15:45 from Dec 7, 2026), when stock futures lock to the ±3% CAS price band and any out-of-band resting orders are automatically cancelled.

### V29: Upfront MIS Leverage (VaR + ELM Peak Margin) & Margin Calculator APIs

SEBI Circular SEBI/HO/MRD2/DCAP/CIR/P/2020/127 dated July 20, 2020 (phased from December 1, 2020 to 100% Phase 4 on September 1, 2021), together with SEBI/HO/MRD2/DCAP/CIR/P/2020/27 (February 24, 2020, fixing Extreme Loss Margin at 3.5% and VaR updates at ≥5 times daily) and NSE/INSP/46485 (November 27, 2020), establishes hard upfront margin floors. For cash intraday (MIS) trades, brokers must collect 100% of applicable VaR + ELM upfront subject to a statutory minimum 20% upfront margin safe-harbor (Para 1.1.12.9)—mathematically capping legal cash intraday leverage at 5× on Group 1 liquid equities (and lower on higher-volatility stocks where VaR+ELM exceeds 20%). For equity derivatives (F&O), brokers must collect 100% of SPAN + Exposure Margin upfront with no intraday broker leverage multiplier. Clearing corporations enforce compliance through at least four random intraday snapshots evaluated against fixed Beginning-of-Day (BOD) margin parameters (NCL Master Circular, May 2, 2025), and NSE/INSP/49929 prohibits passing upfront short-margin penalties to retail clients—explaining strict pre-trade margin rejections across all APIs. Pre-trade margin estimation endpoints are natively available on Kite Connect, DhanHQ, FYERS v3, Angel One (POST /rest/secure/angelbroking/margin/v1/batch), and Upstox (POST /v2/charges/margin, exposing span_margin and upfront requirements).

### V30: Order-to-Trade Ratio (OTR) & Excessive Modification Surveillance for Retail Algos

Because every retail API order carries an algorithmic tag since April 1, 2026, NSE's algorithmic surveillance circulars—originating in NSE/SURV/45016 (July 14, 2020), consolidated in NSE/SURV/67801 (April 30, 2025), amended by NSE/SURV/72668 (February 6, 2026) and NSE/SURV/73597 (April 2, 2026), and consolidated in NSE/SURV/74008 (Ref 313/2026, dated April 30, 2026, PDF)—directly constrain retail algo message behavior.

Surveillance Rule & CircularThreshold / SlabPrescribed Exchange Penalty / ActionDaily Algo OTR (NSE/SURV/45016 / 67801 / 74008)< 50NilDaily Algo OTR (Incremental per algo order)50 to < 250 / 250 to < 500 / 500 to < 1,000 / 1,000 to < 2,000 / ≥ 2,0002 paise / 10 paise / 15 paise / 20 paise / 25 paiseRepetitive Daily OTR Escalation (NSE/SURV/67801)≥ 2,000 on 3 days in 30 rolling trading days; or > 10 penalized days in 30 rolling days15-min next-day cooling-off (Cash blocked 09:15–09:30; F&O risk-reduction mode); 1-hour proprietary trading halt (>10 days)Monthly Symbol/Contract High Algo Messages (NSE/SURV/74008)Monthly ratio > 500 for 3 consecutive months in CM, FO, or CDS (explicitly includes orders within ±0.75% of LTP)₹20,000 penaltyExcessive No-Change Modifications (NSE/SURV/74008)10,000–50,000 / > 50,000 mods/day without changing price or qty₹20,000/day / Immediate algo stoppage + ₹50,000/dayMis-Tagging Algo as Non-Algo (NSE/SURV/74008)1st / after 3rd / after 10th instance (rolling 3-month count via 13th NNF digit)₹20,000/day / ₹50,000/day / ₹1,00,000/day

For the monthly symbol/contract surveillance metric, NSE/SURV/74008 defines the ratio at the Trading Member and specific symbol/contract level as:

$$\text{Symbol/Contract OTR} = \frac{\text{Order Entry} + \text{Order Modification} + \text{Order Cancellation (Algo)}}{\text{Number of Trades (Algo)}}$$

Critically, NSE/SURV/74008 expressly includes orders placed within ±0.75% of LTP in the monthly symbol ratio—and no ±0.75% LTP carve-out appears in the reviewed text of NSE/SURV/67801—so retail algorithms must not rely on a ±0.75% proximity safe harbor to justify rapid order-book churning. Because exchange OTR fines hit the Trading Member, retail brokers enforce hard per-account guardrails (Zerodha: 25 modifications per order and 5,000 daily order requests including rejected calls; Angel One: 1,000 modifications/hour; Dhan: 7,000 orders/day) and reserve contractual rights to suspend noisy API keys.

---

## Section F: Official Broker API Limits & Capabilities Matrix

While all five major retail-algo broker APIs—Zerodha Kite Connect, DhanHQ v2.6, FYERS API v3, Angel One SmartAPI, and Upstox API v2/v3—converged on the ≤ 10 OPS unregistered order limit on April 1, 2026, their architectures diverge sharply across subscription pricing, order-book depth (5 vs. 20 vs. 30 vs. 50 vs. 200 levels), expired options history, rate-limit lockout behavior, and kill-switch APIs.

Capability / LimitZerodha Kite Connect (kiteconnect 5.2.2)DhanHQ v2.6 (dhanhq 2.3.0)FYERS API v3 (fyers-apiv3 3.3.0)Angel One SmartAPI (smartapi-python 1.5.5)Upstox API v2/v3 (upstox-python-sdk 2.31.0)API Subscription CostPersonal ₹0 (no data/WS); Connect ₹500/moTrading ₹0; Data ₹499+GST/30d (per KYB)Standard ₹0; Prime ₹499/mo (₹4,990/yr + GST)₹0 (all trading, WS & historical data free, per Indfolio)₹0 (all APIs free; Plus unlocks 5 WS + D30)Order Rate Limits (Unregistered)10 req/s, 200/min, 5,000/day (raised from 3,000 in 2024; counts rejected invalid calls); 25 mods/order10 req/s, 7,000/day10 req/s, 200/min (Std) / 500/min (Prime), 1L/day (Std) / 5L/day (Prime); >3 min-breaches/day = full-day block9 req/s combined (Place/Mod/Cancel), 500/min, 1,000/hr each (per Nov 2026 Indfolio review; trailing-stop risk)10 req/s (50 req/s SEBI-registered), 500/min, 2,000/30 min (combined Place/Mod/Cancel/Multi/GTT)Quote & Data REST LimitsQuote 1 req/s (500 /quote, 1,000 /ohlc, /ltp); Hist 3 req/s; Gen GET 10/s; no min/hr capData 5 req/s, 1L/day; Quote 1 req/s (1,000 inst/req); Option Chain 1/3s & 10 scrips/8s (RL001)Std: 5,000 req/day (Quotes POST 50 sym/req); Prime: 10/s, 500/m, 5L/day (Quotes 1,000 sym/req)Quote 10/s, 5,000/hr; Hist 3/s, 180/m, 5,000/hr; Order/Pos/Trade book 1/s; Login 1/s, 1,000/hrStandard/Data/Quotes 50/s, 500/m, 2,000/30m (Full Quotes V2/V3 500 inst/req); TOTP login 1/s, 10/m, 60/30m; Funds down 00:00–05:30 ISTRate-Limit HTTP / Error CodeHTTP 429RATE_LIMIT_ERROR / RL001HTTP 429 / Code -429 (Retry-After, X-Retry-After-Ms)HTTP 403 ("exceeding access rate")Standard 429 / UDAPI error codesWebSocket Connections & Symbols3 conns × 3,000 inst (9,000 max)5 conns × 5,000 inst (100/msg; >5 kicks oldest w/ code 805)Data WS: 100 sym (Std) / 5,000 sym (Prime) total across conns3 conns × 1,000 tokens per WS session (WS 2.0)V3 Normal: 2 conns (5,000 ltpc, 3,000 greeks, 2,000 full; comb 1,500–2,000). Plus: 5 conns (V2 WS discontinued)Max Market Depth via WebSocket5 levels (MODE_FULL)5 levels (Full), 20 levels (50 inst/conn), 200 levels (1 inst/conn)5 levels (Data WS); 50-level TBT (1 sym Std / 15 sym across 3×5 conns Prime)5 levels (WS 2.0)5 levels (full); 30 levels (full_d30, 50 inst indiv / 1,500 comb on Upstox Plus)Historical Candle Depth & Chunking1m: 60d/req (~2015+); 3–10m: 100d; 15–30m: 200d; 60m: 400d; Day: 2,000d (~1990s+)Intraday 5 yrs w/ OI; Daily w/ OIDaily 5y (Std) / 25+y (Prime); Intraday 1y / 5+y; Seconds N/A / 30d1m: 30d/req; 3m: 90d; Day: 2,000d/req1m: 1 mo/req; 30m & Day: 1y/req; Wk/Mo: 10y (V3 expanded intervals)Expired F&O Historical DataContinuous daily futures only (continuous=1); NO expired optionsYes — rolling expired options w/ IV, OI, volume (v2.3+)Yes — Daily 2y (Std) / 7+y (Prime) + Greeks (include_greeks); Intraday 10 req/d (Std) / Prime limitsNot documentedYes — Expired Future/Option Contracts & Expired Candles (1m–day)CAS & Order FeaturesCAS ref/indicative/imbalance in depth; market_protection paramCAS Live Feed WS (v2.6, Aug 10, 2026); Super/Conditional/Multi/Exit All; auto-MPPCAS states (CAS_START, CAS_MKT_ORD_RESTRICT) & Quotes CAS fields; Async orders (/orders/async); CO/BO deprecated Aug 2026 → Position TPSL; auto-MPP; isCasEligibleDedicated CAS Docs; Market & IOC banned for algos (per Apr 2026 notice)Full Market Quotes V3 live CAS data; market_protection (-1, 1–25, 0 rejected); Exit AllProgrammatic Kill SwitchConsole UI only (No API)Yes (POST /v2/killswitch, POST /v2/pnlExit)Yes (POST /api/v3/killswitch/activate)No REST API documentedYes (POST /v2/user/kill-switch, segment-level, 12h cooldown)Instrument Master URLhttps://api.kite.trade/instruments (gzip CSV, refresh ~08:30)https://images.dhan.co/api-data/api-scrip-master-detailed.csvhttps://public.fyers.in/sym_details/NSE_CM_sym_master.jsonhttps://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json (strikes & ticks ×100!)https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz (~60 MB)

---

## Section G: NSE Website Endpoints, Terms of Use & Official Market Data Feeds (V31–V33)

### V31: NSE Website Unofficial API Endpoints Status (Audited November 2026)

Source-code inspection of nsepython v2.101 (released October 7, 2026; nsepython/rahu.py) confirms active churn on www.nseindia.com internal XHR endpoints behind Akamai Bot Manager, which validates session cookies (nsit, _abck, ak_bmsc, bm_sv) alongside TLS/JA3 fingerprints and forces unofficial scrapers into browser impersonation (e.g., curl_cffi chrome124) with warm-up visits to / and /option-chain. Legacy routes /api/quote-equity and /api/equity-stockIndices?index=SECURITIES IN F%26O are retired (the latter is intercepted and redirected to a pre-open fallback inside nsepython). Active unofficial internal XHR routes as of late 2026—subject to the Terms of Use restrictions detailed in V32—include /api/NextApi/apiClient/GetQuoteApi with functionName=getSymbolData (cash quotes), getSymbolDerivativesData (derivatives/index quotes), and getOptionChainData (expiry-filtered option chains), alongside /api/market-data-pre-open?key=FO and /api/holiday-master?type=trading.

Separately, NSE's static archive host (nsearchives.nseindia.com) and index host (niftyindices.com) continue serving public EOD reports, reference CSVs, and official XML RSS feeds: CM-UDiFF Common Bhavcopy archives (effective July 8, 2024), EQUITY_L.csv, sec_list.csv (price bands), fo_mktlots.csv, NSE_FO_contract_ddmmyyyy.csv.gz, fo_secban_ddmmyyyy.csv, fao_participant_oi_ddmmyyyy.csv, constituent lists (ind_nifty50list.csv, ind_nifty100list.csv, ind_nifty200list.csv), and RSS feeds (Online_announcements.xml, Corporate_action.xml, brsr.xml).

### V32: NSE Terms of Use on Scraping, Caching & Automated Access

NSE's official Website Terms of Use (https://www.nseindia.com/static/nse-terms-of-use) unambiguously prohibit scraping, automated harvesting, storage in electronic retrieval systems, and reverse engineering without prior written permission. Section 8 states verbatim: "User agrees that any information or content or data on the Website / Mobile Application shall not be copied, modified, reverse engineer, reproduced, uploaded, transmitted, posted, stored (either in hardcopy or in an electronic retrieval system), adapted, altered, translated, disseminated, distributed, displayed, performed, broadcasted, published, hyperlinked, sold, marketed, licensed, rented, leased or distributed in any form, without prior written permission of NSE." Section 13 further bars any user from taking "any action that imposes an unreasonable or disproportionately large load on the Website / Mobile Application's infrastructure" or attempting to "decipher, decompile, disassemble or reverse engineer any of the software comprising or in any way making up a part of the Website / Mobile Application," while Section 19 prohibits proxy-server caching and empowers NSE to terminate access without notice and block offending IP addresses. Production trading stacks must therefore avoid scraping www.nseindia.com/api/* via unofficial wrappers (nsepython, nsetools, BennyThadikaran/NseIndiaApi) due to both contractual breach and constant Akamai WAF breakage risk.

### V33: NSE Data & Analytics Official Domestic Pricing (Effective April 1, 2026) & Compliant Alternatives

Official direct exchange feeds are licensed through NSE Data & Analytics Ltd. under its domestic fee schedule effective April 1, 2026 (PDF; all figures INR per annum, exclusive of applicable taxes).

NSE Data & Analytics Product Category (Effective Apr 1, 2026)Single Site / Medium (INR/yr, excl. GST)Global / Multi-Site (INR/yr)Key Commercial RulesNon-Display Real-Time (Algo): CM / F&O L1₹23,90,000 each segment₹37,60,000 eachMulti-level subscriptions pay 100% of highest tier + 25% of lower tiers; backup link ₹2,12,000/yr.Non-Display Real-Time (Algo): CM / F&O L2₹32,90,000 each segment₹54,60,000 eachPrior written license mandatory before any client feed redistribution.Non-Display Real-Time (Algo): CM L3 / CM TBT₹34,50,000 (L3) / ₹51,90,000 (TBT)₹55,70,000 / ₹84,30,000Currency Non-Display: L1 ₹10.1L, L2 ₹13.8L, TBT ₹17.0L.Internal-Display Real-Time: CM / F&O L1 & L2₹24,40,000 (L1) / ₹35,50,000 (L2)₹34,50,000 / ₹49,30,000Index Feed: ₹4.6L Non-Display / ₹4.0L Internal-Display.Snapshot Feeds (CM or F&O)Realtime L1: ₹29.2L Web / ₹23.45L Mobile; 1m ₹16.0L; 5m ₹4.2L; 15m-Delayed 1m ₹1.2LPer medium (Web & Mobile billed separately)15-min Delayed L1 streaming: ₹1,40,000/site.EOD & Historical Data (CM or F&O)EOD ₹1,00,000; Hist Trade ₹1,10,000 (Edu ₹22k); EOD/Hist Order & Trade ₹12,50,000 (Edu ₹6.25L)Order & Trade Global: ₹31,30,000+50% fixed fee per additional delivery channel.Corporate Data / Bond Market DataRealtime/Non-Display ₹10,60,000; EOD Corp ₹5,00,000; Corp Bond ₹3,40,000Per siteCovers corporate disclosures & announcements feeds.

For individual self-trading systems, licensed broker APIs (Angel One, Upstox, and FYERS Standard at ₹0; DhanHQ Data at ₹499+GST/30 days; Zerodha Connect at ₹500/month; FYERS Prime and Groww Trade API at ₹499+GST/month) remain the sole economically viable compliant source for real-time ticks and intraday candles, strictly limited to personal, non-redistributed use (broker Terms uniformly prohibit public display or third-party redistribution). Official NSE UDiFF Bhavcopy downloads serve EOD backtesting, whereas commercial redistribution or multi-user research platforms require licensing directly from NSE Data & Analytics or an authorized exchange data vendor such as Accelpix.

---

## Section H: Official NSE 2026 & 2027 Holiday Calendars & 2026 Muhurat Timing (V34)

NSE notified its 2026 trading holiday calendar via NSE/CMTR/71775 (Capital Market) and NSE/FAOP/71777 (Ref 212/2025, F&O, PDF), both dated December 12, 2025, listing 15 scheduled weekday holidays and 4 weekend festivals. NSE later declared one ad-hoc trading holiday on Thursday, January 15, 2026 (Maharashtra Municipal Corporation Elections) via NSE/CMTR/72260 dated January 12, 2026, bringing 2026 to 16 weekday closures.

As of Saturday, November 28, 2026, only one weekday trading holiday remains in 2026: Friday, December 25, 2026 (Christmas), leaving 22 trading days in December 2026 with the final trading session on Thursday, December 31, 2026. The full verified 2026 weekday closure schedule comprises: Jan 15 (Thu, Maharashtra Elections — ad-hoc), Jan 26 (Mon, Republic Day), Mar 03 (Tue, Holi), Mar 26 (Thu, Shri Ram Navami), Mar 31 (Tue, Shri Mahavir Jayanti), Apr 03 (Fri, Good Friday), Apr 14 (Tue, Dr. Baba Saheb Ambedkar Jayanti), May 01 (Fri, Maharashtra Day), May 28 (Thu, Bakri Id), Jun 26 (Fri, Muharram), Sep 14 (Mon, Ganesh Chaturthi), Oct 02 (Fri, Mahatma Gandhi Jayanti), Oct 20 (Tue, Dussehra), Nov 10 (Tue, Diwali-Balipratipada), Nov 24 (Tue, Prakash Gurpurb Sri Guru Nanak Dev), and Dec 25 (Fri, Christmas — remaining). Weekend festivals noted in the circular were Feb 15 (Sun, Mahashivratri), Mar 21 (Sat, Id-Ul-Fitr), Aug 15 (Sat, Independence Day), and Nov 08 (Sun, Diwali Laxmi Pujan — Muhurat).

### Verified 2026 Diwali Muhurat Trading Session (Held November 8, 2026)

Under NSE/FAOP/76940 (Ref 142/2026, dated October 19, 2026, PDF), NSE conducted the 2026 Diwali Muhurat Trading session on Sunday, November 8, 2026 in an afternoon window (departing from traditional evening 18:00–19:00 slots), applying the September 7, 2026 two-stage pre-open rules and CAS futures band alignment:

Muhurat Session Stage (Sun, Nov 8, 2026)Start – End (IST)Operational RulePre-Open Entry (Limit & Market)14:05 – 14:10Order entry, modification, and cancellation for both limit and market orders.Pre-Open Entry (Limit-Only + Random Close)14:10 – 14:15Limit-only entry/mod/cancel; market orders locked; system-driven random closure in last 2 minutes.Pre-Open Matching & Buffer14:15 – 14:17 / 14:17 – 14:20Equilibrium matching & confirmation followed by 3-minute buffer.Normal Market (CTS — F&O)14:20 – 15:40Stock & index futures price bands aligned with Equity Cash CAS at 15:15 IST.Trade Modification Window14:20 – 15:50All executed trades carried full settlement obligations.

### Official 2027 NSE Holiday Calendar Status (Unpublished as of November 28, 2026)

No official NSE circular notifying 2027 trading holidays has been published yet as of late November 2026; independent calendar checks through November 25–26, 2026 (Potoos Research and StockNotify) confirm NSE has not yet released its 2027 notice, which typically arrives in mid-December (the 2026 circular was issued December 12, 2025). Consequently, all 2027 lists circulating on third-party sites (financecalendar.com, gstmunshi.com) and inside pandas_market_calendars v5.6.1 (PR #437) must be flagged as provisional and unverified until NSE publishes its official December circular. Because an unusually high number of statutory Indian festivals fall on weekends in 2027 (May 1, Aug 15, Sep 4, Oct 2, Oct 9, Oct 30, Nov 14, Dec 25), third-party projections identify 10 provisional weekday closures: Jan 26 (Tue, Republic Day), Mar 10 (Wed, Id-Ul-Fitr), Mar 22 (Mon, Holi), Mar 26 (Fri, Good Friday), Apr 14 (Wed, Ambedkar Jayanti), Apr 15 (Thu, Ram Navami), Apr 19 (Mon, Mahavir Jayanti), May 17 (Mon, Bakri Id), Jun 16 (Wed, Muharram), and Oct 29 (Fri, Diwali Laxmi Pujan / expected Muhurat). From a software-engineering perspective, note that exchange_calendars still omits XNSE (supporting only XBOM), whereas pandas_market_calendars v5.5.0+/v5.6.1 overhauled its curated NSE calendar—yet live bots should still ingest NSE's official circular upon publication.

---

## Section I: Income Taxation of Intraday Equity vs. F&O (V35)

On April 1, 2026, the Income-tax Act, 2025 replaced the Income-tax Act, 1961 for Tax Year 2026–27 (April 1, 2026 – March 31, 2027), retiring the dual Previous Year / Assessment Year terminology in favor of a single Tax Year. Returns for FY 2025–26 remain governed by the 1961 Act, while brought-forward pre-transition losses remain protected under Section 536(2)(m)–(n) of the 2025 Act. Cross-referencing statutory section indexes (legitquest.com) and 2026 tax-practitioner guides (Quicko, QuantPower, HeyArtha, TaxGuru) confirms that substantive trading-income rules carried forward intact under renumbered sections:

DimensionIntraday Equity TradingEquity & Index F&O (Recognized Exchanges)Statutory Section (2025 Act / 1961 Act)Income ClassificationSpeculative Business Income (PGBP — treated as a separate business)Non-Speculative Business Income (PGBP)Sec 66(31), 66(33), 26(3) (Sec 43(5), 28)Tax Rate & ITR FormSlab rates (old or new regime); ITR-3 (Balance Sheet + P&L)Slab rates; ITR-3 (or ITR-4 only if opting for presumptive scheme)Normal slab ratesSame-Year Loss Set-OffOnly against speculative business profitsAgainst any business profit (incl. speculative) and any other head except SalarySec 108, 109 (Sec 70, 71)Loss Carry-Forward4 tax years (against speculative profit only)8 tax years (against business income only)Sec 113 (Sec 73); Sec 112 (Sec 72)Timely Filing ConditionMandatory filing on or before original statutory due dateMandatory filing on or before original statutory due dateSec 121 (Sec 80 r/w 139(3))STT Tax Treatment100% deductible business expense (alongside brokerage, GST, API/server fees)100% deductible business expenseSec 32(k) (Sec 36(1)(xv)); expressly disallowed for Delivery Capital Gains

### ICAI Turnover Calculation Method

Because neither the 1961 Act nor the 2025 Act defines derivatives turnover, tax auditors apply the ICAI Guidance Note on Tax Audit (Revised 2025/2026 edition, currently framed for Section 44AB pending ICAI's formal Section 63 re-issuance) solely to evaluate books, audit, and presumptive thresholds—not to calculate taxable income. Contract notional value is never turnover. For intraday equity, turnover equals the trade-wise aggregate of positive and negative differences (absolute P&L sum). For F&O, turnover equals:

$$\text{F\&O Turnover} = \sum |\text{Favourable Differences (Profits)}| + \sum |\text{Unfavourable Differences (Losses)}| + \text{Option Sale Premium (Counted Once Only)}$$

Crucially, the revised ICAI Guidance Note specifies that premium received on the sale of options is counted only once—when a closed option trade's realized profit or loss already incorporates the sale premium, do not add the premium a second time (add sale premium separately only when not already included in closed-trade differences, such as short options expiring worthless). Reverse-trade differences and delivery-settlement differences (trade price minus settlement price) are included, and turnover must be aggregated across all brokers and all trading segments of the taxpayer.

### Books of Account, Tax Audit & Presumptive Thresholds

Individuals and HUFs must maintain books of account under Section 62 (old Section 44AA) if business turnover exceeds ₹25 lakh or business income exceeds ₹2.5 lakh in any of the three preceding years. Under Section 63 (old Section 44AB), tax audit reports transition to Form 26 (replacing Forms 3CA/3CB/3CD) and remain restricted to Chartered Accountants holding a Certificate of Practice. The standard ₹1 crore business audit threshold rises to ₹10 crore whenever both cash receipts ≤ 5% and cash payments ≤ 5%—a condition met by virtually every exchange-traded equity and F&O trader because settlements flow 100% digitally through banking rails. Where digital turnover stays at or below ₹10 crore and the trader has never opted into presumptive taxation, no tax audit is required even in a loss year.

Resident individuals with business turnover up to ₹2 crore (₹3 crore when cash receipts ≤ 5%) may optionally elect presumptive taxation under Section 58 (old Section 44AD), declaring deemed profit of 6% (digital) or 8% (cash). However, opting out or declaring profit below 6% within five years triggers a mandatory 5-year audit lock-in whenever total income exceeds the basic exemption limit, and several tax commentators advise reviewing Section 63's new wording with a Chartered Accountant if presumptive taxation was ever previously elected. Finally, because secondary tax commentary diverges on whether the non-audit business ITR due date shifted from July 31 to August 31 following the Finance Act 2026, traders carrying forward intraday or F&O losses for Tax Year 2026–27 should verify the notified CBDT deadline with a CA well before July 31.

---

## Machine-Readable Configuration Output (config/market_rules.yaml)

The YAML 1.2 configuration below encodes all verified compliance rules, circular identifiers, dual-regime CAS cutovers (CAS v1.0 active through December 6, 2026 → CAS v2.0 effective December 7, 2026), statutory cost schedules, tick ladders, broker API quotas, and provisional 2027 holiday flags. All HH:MM clock strings are explicitly double-quoted to prevent YAML 1.1 sexagesimal coercion.

```yaml
schema_version: "2026.11.28"
as_of_date: "2026-11-28"
timezone: "Asia/Kolkata"
currency: "INR"

upcoming_cutovers:
  - date: "2026-12-07"
    description: "SEBI CAS v2.0 overhaul: CTS restored to 15:30, CAS 15:30-15:40, F&O to 15:45 (expiring index F&O stops 15:30), expiry settlement reverts to 15:00-15:30 CTS VWAP"
    circulars:
      - "HO/47/11/11(3)2025-MRD-POD2/I/23843/2026"
      - "NSE/CMTR/77355"
      - "NSE/FAOP/77356"
  - date: "2026-12-31"
    description: "Upstox API Rs 10/order brokerage promo expiry (excl. GTT)"
  - date: "2027-01-01"
    description: "BSE SENSEX lot size increases 20 -> 25 for Jan 2027+ expiries (BSE Notice 20260930-58)"
  - date: "2027-02-08"
    description: "SEBI CAS v2.0 Para 4.8: pending CTS iceberg orders within +/-3% carry forward to CAS as fully disclosed limit orders unless opted out"
    circulars:
      - "HO/47/11/11(3)2025-MRD-POD2/I/23843/2026"

retail_algo_compliance:
  circulars:
    sebi_framework: "SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/0000013"
    sebi_framework_date: "2025-02-04"
    sebi_ext_1: "SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/108"
    sebi_ext_2_glide_path: "SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/132"
    universal_effective_date: "2026-04-01"
    nse_impl_standards: "NSE/INVG/67858"
    nse_operational_modalities: "NSE/INVG/69255"
    nse_empanelment_corrigendum: "NSE/INVG/70309"
    nse_faq_date: "2025-11-03"
    nse_order_rules: "NSE/MSD/67753"
    sebi_family_definition: "SEBI/HO/MIRSD/MIRSD-PoD1/P/CIR/2024/169"
    bse_tech_savvy_enforcement: "20261123-13"
    bse_tech_savvy_date: "2026-11-23"
  static_ip:
    mandatory_for_order_apis: true
    open_apis_permitted: false
    max_ips_per_client_standard: 2 # 1 primary + 1 optional secondary
    max_changes_per_calendar_week: 1
    family_sharing_permitted: true
    family_members_individual:
      - "self"
      - "spouse"
      - "dependent_children"
      - "dependent_parents"
    tech_savvy_undertaking_required: true
    exchange_grievance_recourse_waived_for_client_algo_logic: true
    broker_routing_server_country: "IN"
    client_monthly_mock_required: false
  ops_threshold:
    tops_limit_per_exchange_segment: 10
    measurement_clock: "broker_server_calendar_second"
    unregistered_algo_single_api_key_only: true
    generic_algo_id_below_tops: "99999"
    nnf_client_direct_api_prefix_12: "444444444444"
    nnf_13th_digit_algo: ["0", "2", "4"]
  authentication:
    oauth_required: true
    two_factor_required: true
    daily_mandatory_logout: true
    audit_trail_retention_years: 5
  order_type_rules:
    naked_market_orders_allowed: false
    commodity_algo_ioc_allowed: false
    mpp_required_for_market_and_slm: true
  categories:
    broker_role: "principal"
    algo_provider_role: "agent"
    black_box_requires_sebi_ra: true
    black_box_requires_exchange_empanelment: true
    black_box_requires_research_report_per_algo: true
    multi_ra_black_box_hosting_allowed: false
    vendor_algo_must_host_on_broker_server: true

market_sessions:
  pre_open_effective_2026_09_07:
    circular: "HO/47/11/11(3)2025-MRD-POD2/I/2765/2026"
    effective_date: "2026-09-07"
    applies_to_cash: true
    applies_to_fno_futures: true
    fno_pre_open_effective_date: "2025-12-06"
    fno_pre_open_circular: "SEBI/HO/MRD/TPD-1/P/CIR/2025/79"
    fno_pre_open_scope: "current_month_futures_and_next_month_last_5_trading_days"
    applies_to_fno_options: false
    entry_limit_and_market_start: "09:00"
    entry_limit_and_market_end: "09:05"
    entry_limit_only_start: "09:05"
    entry_limit_only_end: "09:10"
    random_close_window: ["09:08", "09:10"]
    matching_start: "09:10"
    matching_end: "09:12"
    buffer_start: "09:12"
    buffer_end: "09:15"
    market_order_priority_over_limit: true
    iceberg_and_sl_allowed: false

  cas_v1_active_until_2026_12_06:
    effective_from: "2026-08-03"
    effective_until: "2026-12-06"
    circulars:
      - "HO/47/11/11(3)2025-MRD-POD2/I/2765/2026"
      - "NSE/FAOP/74467"
      - "NSE/CMTR/74466"
      - "NSE/CMTR/75479"
    cash_cas_stocks_cts: ["09:15", "15:15"]
    cash_non_cas_stocks_cts: ["09:15", "15:30"]
    cas_reference_price_vwap_window: ["15:00", "15:15"]
    cas_price_band_pct: 3.0
    cas_transition: ["15:15", "15:20"]
    cas_entry_limit_and_market: ["15:20", "15:25"]
    cas_entry_limit_only: ["15:25", "15:30"]
    cas_random_close_window: ["15:28", "15:30"]
    cas_matching: ["15:30", "15:35"]
    cas_buffer: ["15:35", "15:50"]
    post_close: ["15:50", "16:00"]
    fno_normal_session: ["09:15", "15:40"]
    fno_close_vwap_window: ["15:10", "15:40"]
    fno_trade_modification_end: "16:15"
    stock_futures_dynamic_flex_disabled: ["15:15", "15:40"]
    expiry_settlement_method: "cas_closing_price"

  cas_v2_effective_2026_12_07:
    effective_from: "2026-12-07"
    order_carryover_para_4_8_effective_from: "2027-02-08"
    circulars:
      - "HO/47/11/11(3)2025-MRD-POD2/I/23843/2026"
      - "NSE/CMTR/77355"
      - "NSE/FAOP/77356"
    cash_cas_stocks_cts: ["09:15", "15:30"]
    cash_non_cas_stocks_cts: ["09:15", "15:30"]
    cas_reference_price_vwap_window: ["15:15", "15:30"]
    cas_price_band_pct: 3.0
    cas_transition: ["15:30", "15:31"]
    cas_entry_limit_and_market: ["15:31", "15:36"]
    cas_entry_limit_only: ["15:36", "15:40"]
    cas_random_close_window: ["15:38", "15:40"]
    cas_matching: ["15:40", "15:45"]
    cas_buffer: ["15:45", "15:50"]
    post_close: ["15:50", "16:00"]
    fno_stock_derivatives_all_days: ["09:15", "15:45"]
    fno_index_derivatives_non_expiry_days: ["09:15", "15:45"]
    fno_expiring_index_derivatives_on_expiry_day: ["09:15", "15:30"]
    fno_daily_close_vwap_window: ["15:15", "15:45"]
    fno_trade_modification_end: "16:15"
    stock_futures_dynamic_flex_disabled: ["15:30", "15:45"]
    expiry_settlement_method: "cts_last_30_min_vwap"
    expiry_settlement_vwap_window: ["15:00", "15:30"]
    excluded_on_scheme_of_arrangement_ex_date: true

  broker_mis_auto_square_off_cas_v1_nov_2026:
    note: "Verify broker circulars around 2026-12-07 for expected CAS-stock MIS cutoff restoration toward 15:20-15:25"
    zerodha:
      cas_stocks: "15:12"
      non_cas_stocks: "15:25"
      fno_mis: "15:26"
      fee_pre_gst_inr: 50.0
      fee_incl_gst_inr: 59.0
      billing_unit: "per_order"
      max_qty_per_cash_slice: 30000
    dhan:
      cas_stocks: "15:10"
      non_cas_stocks: "15:10"
      fno_mis: "15:25"
      fee_pre_gst_inr: 20.0
      fee_incl_gst_inr: 23.6
      billing_unit: "per_order"
    fyers:
      cas_stocks: "15:05"
      non_cas_stocks: "15:20"
      fno_mis: "15:25"
      fee_pre_gst_inr: 50.0
      fee_incl_gst_inr: 59.0
      billing_unit: "per_executed_order"
    angel_one:
      cas_stocks: "15:10"
      non_cas_stocks: "15:10"
      robo_bracket_orders: "15:05"
      fno_mis: "15:20"
      fee_pre_gst_inr: 0.0 # normal brokerage only, no extra penalty
      billing_unit: "per_order"
    upstox:
      cas_stocks: "15:10"
      cas_new_order_cutoff: "15:09"
      non_cas_stocks: "15:25"
      fno_mis: "15:25"
      fee_pre_gst_inr_standard: 75.0
      fee_incl_gst_inr_standard: 88.5
      fee_pre_gst_inr_plus: 50.0
      fee_incl_gst_inr_plus: 59.0
      billing_unit: "per_order"
    groww:
      cas_stocks: "15:05"
      non_cas_stocks: "15:20"
      fno_mis: "15:20"
      fee_pre_gst_inr: 50.0
      fee_incl_gst_inr: 59.0
      billing_unit: "per_position"

equity_derivatives:
  sebi_strengthening_circular: "SEBI/HO/MRD/TPD-1/P/CIR/2024/132"
  min_contract_value_index_inr: 1500000
  min_contract_value_index_effective: "2024-11-20"
  min_contract_value_single_stock_inr: 500000
  expiry_day_rules:
    sebi_circular: "SEBI/HO/MRD/TPD-1/P/CIR/2025/76"
    nse_circular: "NSE/FAOP/68747"
    effective_expiries_from: "2025-09-01"
    nse_expiry_weekday: "Tuesday"
    bse_expiry_weekday: "Thursday"
    holiday_shift_rule: "previous_trading_day"
    nse_weekly_expiry_indices: ["NIFTY"]
    bse_weekly_expiry_indices: ["SENSEX"]
    one_weekly_expiry_effective: "2024-11-20"
  risk_controls:
    extra_expiry_day_elm_short_index_options_pct: 2.0
    extra_elm_effective: "2024-11-20"
    upfront_option_premium_buyer_effective: "2025-02-01"
    expiry_day_calendar_spread_removed_effective: "2025-02-01"
    intraday_index_position_monitoring_effective: "2025-04-01"
    futeq_index_option_limits_circular: "SEBI/HO/MRD/TPD-1/P/CIR/2025/79"
    futeq_net_eod_limit_cr: 1500
    futeq_gross_eod_limit_cr: 10000
    futeq_normal_impl_effective: "2025-12-06"
  nse_index_lot_sizes:
    circular: "NSE/FAOP/70616"
    review_cadence: "semi_annual"
    effective_for_jan_2026_onward: true
    NIFTY: 65
    BANKNIFTY: 30
    FINNIFTY: 60
    MIDCPNIFTY: 120
    NIFTYNXT50: 25
  bse_index_lot_sizes_reference:
    SENSEX_until_2026_12_expiry: 20
    SENSEX_from_2027_01_expiry: 25
    BANKEX: 30
    SENSEX50: 75

transaction_costs:
  stt:
    statute: "Finance Act, 2026"
    presidential_assent: "2026-03-30"
    nse_circular: "NSE/FATAX/73524"
    effective_date: "2026-04-01"
    equity_delivery_buy_pct: 0.10
    equity_delivery_sell_pct: 0.10
    equity_intraday_sell_pct: 0.025
    equity_futures_sell_pct: 0.05
    equity_options_sell_premium_pct: 0.15
    equity_options_exercised_intrinsic_buyer_pct: 0.15
    equity_oriented_fund_delivery_sell_pct: 0.001
  nse_exchange_charges:
    true_to_label_circular: "SEBI/HO/MRD/TPD-1/P/CIR/2024/92"
    true_to_label_effective: "2024-10-01"
    nse_flat_circular: "NSE/FA/64323"
    nse_ipft_resplit_circular: "NSE/FA/73061"
    nse_ipft_resplit_effective: "2026-03-01"
    cash_txn_pct_each_side: 0.0030699
    cash_ipft_pct_each_side: 0.0000001 # Rs 0.01 per crore
    cash_combined_pct_each_side: 0.00307
    futures_txn_pct_each_side: 0.0018299
    futures_ipft_pct_each_side: 0.0000001 # Rs 0.01 per crore
    futures_combined_pct_each_side: 0.00183
    options_txn_pct_premium_each_side: 0.0355299
    options_ipft_pct_premium_each_side: 0.0000001 # Rs 0.01 per crore
    options_combined_pct_premium_each_side: 0.03553
    currency_futures_txn_pct: 0.00035
    currency_options_txn_pct: 0.0311
  bse_exchange_charges:
    cash_txn_pct_each_side: 0.00375
    futures_txn_pct_each_side: 0.0
    sensex_bankex_options_pct_premium: 0.0325
    stock_and_sensex50_options_pct_premium: 0.005
    ipft_applicable: false
  sebi_turnover_fee:
    standard_inr_per_crore_each_side: 10.0 # 0.0001%
    agri_commodity_inr_per_crore: 1.0
    debt_inr_per_crore: 2.5
  stamp_duty:
    effective_date: "2020-07-01"
    side: "buy_only"
    gst_applicable: false
    equity_delivery_buy_pct: 0.015
    equity_intraday_buy_pct: 0.003
    equity_futures_buy_pct: 0.002
    equity_options_buy_premium_pct: 0.003
    currency_derivatives_buy_pct: 0.0001
  gst:
    rate_pct: 18.0
    taxable_base:
      - "brokerage"
      - "exchange_transaction_charges"
      - "nse_ipft"
      - "clearing_member_charges"
      - "sebi_turnover_fee"
    excluded_from_base:
      - "stt"
      - "stamp_duty"
  eod_netting_applies_regardless_of_product_tag: true
  brokers:
    zerodha:
      delivery_brokerage: 0.0
      intraday_pct: 0.03
      intraday_cap_inr: 20.0
      futures_pct: 0.03
      futures_cap_inr: 20.0
      options_flat_inr: 20.0
      fno_shortfall_brokerage_inr: 40.0
      fno_shortfall_trigger: "negative_balance_or_cash_collateral_shortfall_gt_500000_inr"
      api_personal_monthly_inr: 0.0
      api_connect_monthly_inr: 500.0
      dp_sell_charge_incl_gst_inr: 15.34
      clearing_member_charge_client: 0.0
    dhan:
      delivery_brokerage: 0.0
      intraday_pct: 0.03
      intraday_cap_inr: 20.0
      futures_flat_inr: 20.0
      options_flat_inr: 20.0
      api_trading_monthly_inr: 0.0
      api_data_30d_pre_gst_inr: 499.0
      dp_sell_charge_verified: null # verify directly on Dhan tariff sheet
      clearing_member_charge_client: 0.0
    fyers:
      standard_delivery_pct: 0.30
      standard_delivery_cap_inr: 20.0
      standard_intraday_futures_pct: 0.03
      standard_intraday_futures_cap_inr: 20.0
      standard_options_flat_inr: 20.0
      prime_monthly_pre_gst_inr: 499.0
      prime_annual_pre_gst_inr: 4990.0
      prime_cap_inr: 15.0
      api_standard_monthly_inr: 0.0
      dp_sell_charge_pre_gst_inr: 12.50
      dp_sell_charge_incl_gst_inr: 14.75
      standard_passes_through_fno_clearing_charges: true
    angel_one:
      delivery_pct: 0.10
      delivery_min_inr: 5.0
      delivery_cap_inr: 20.0
      intraday_cap_inr: 20.0
      futures_cap_inr: 20.0
      options_flat_inr: 20.0
      api_monthly_inr: 0.0
      dp_sell_charge_pre_gst_inr: 20.0
      dp_sell_charge_incl_gst_inr: 23.60
    upstox:
      standard_cap_inr: 20.0
      api_promo_flat_inr: 10.0
      api_promo_valid_until: "2026-12-31"
      api_promo_excludes_gtt: true
      api_monthly_inr: 0.0
      dp_sell_charge_pre_gst_inr: 20.0
      dp_sell_charge_incl_gst_inr: 23.60
    groww:
      delivery_intraday_pct: 0.10
      delivery_intraday_min_inr: 5.0
      delivery_intraday_cap_inr: 20.0
      futures_options_flat_inr: 20.0
      api_monthly_pre_gst_inr: 499.0
      dp_sell_charge_verified: null # verify directly on Groww tariff sheet

microstructure:
  tick_sizes:
    circulars:
      cash: "NSE/CMTR/67133"
      stock_futures: "NSE/FAOP/67134"
      index_futures: "NSE/FAOP/67135"
      stock_options_sub_250_reported: "NSE/FAOP/70382"
    effective_date: "2025-04-15"
    stock_options_sub_250_reported_effective: "2025-11-03"
    review_cadence: "monthly_last_trading_day"
    always_read_live_contract_master: true
    cash_and_stock_futures_bands:
      - {min_gt: 0, max_lt: 250, tick: 0.01}
      - {min_ge: 250, max_le: 1000, tick: 0.05}
      - {min_gt: 1000, max_le: 5000, tick: 0.10}
      - {min_gt: 5000, max_le: 10000, tick: 0.50}
      - {min_gt: 10000, max_le: 20000, tick: 1.00}
      - {min_gt: 20000, max_le: null, tick: 5.00}
    index_futures_bands:
      - {min_ge: 0, max_le: 15000, tick: 0.05}
      - {min_gt: 15000, max_le: 30000, tick: 0.10}
      - {min_gt: 30000, max_le: null, tick: 0.20}
    index_options_tick: 0.05
    stock_options_tick_baseline_consolidated_apr_2026: 0.05
    stock_options_tick_underlying_lt_250_reported: 0.01
  price_bands:
    non_fno_fixed_bands_pct: [2, 5, 10, 20]
    nse_price_band_file_url: "https://nsearchives.nseindia.com/content/equities/sec_list.csv"
    fno_dynamic_initial_band_pct: 10.0
    fno_dynamic_flex_increment_pct: 5.0
    fno_dynamic_cooloff_minutes: 15
    fno_dynamic_cooloff_last_30m_minutes: 5
  peak_margin:
    circular: "SEBI/HO/MRD2/DCAP/CIR/P/2020/127"
    phase_4_100pct_effective: "2021-09-01"
    cash_mis_min_upfront_pct: 20.0 # max 5x leverage
    cash_elm_pct: 3.5
    fno_upfront_pct: 100.0 # SPAN + Exposure
    min_intraday_snapshots: 4
    snapshot_margin_basis: "fixed_bod_parameters"
  otr_surveillance:
    consolidated_circular: "NSE/SURV/74008"
    consolidated_date: "2026-04-30"
    daily_algo_otr_slabs_paise_incremental:
      - {min_ge: 0, max_lt: 50, paise: 0}
      - {min_ge: 50, max_lt: 250, paise: 2}
      - {min_ge: 250, max_lt: 500, paise: 10}
      - {min_ge: 500, max_lt: 1000, paise: 15}
      - {min_ge: 1000, max_lt: 2000, paise: 20}
      - {min_ge: 2000, max_lt: null, paise: 25}
    cooling_off_15m_trigger: "otr_ge_2000_on_3_days_in_30_rolling_trading_days"
    prop_halt_1hr_trigger: "penalized_gt_10_days_in_30_rolling_trading_days"
    monthly_symbol_ratio_threshold: 500
    monthly_symbol_ratio_includes_within_0_75pct_ltp: true
    monthly_symbol_penalty_3_consec_months_inr: 20000
    no_change_mod_penalty_10k_to_50k_inr_per_day: 20000
    no_change_mod_penalty_gt_50k_inr_per_day: 50000
    no_change_mod_gt_50k_stops_algo: true

broker_apis:
  zerodha_kite_connect:
    python_sdk_latest: "kiteconnect==5.2.2"
    order_ops: 10
    order_per_min: 200
    order_per_day_cap: 5000 # 2026 FAQ; counts rejected invalid requests
    max_modifications_per_order: 25
    quote_rps: 1
    historical_rps: 3
    ws_max_connections: 3
    ws_max_instruments_per_conn: 3000
    ws_max_depth: 5
    ipv6_supported: true
    static_ip_read_exempt: true
    login_automation_allowed_by_tos: false
    token_expiry_ist: "06:00"
    market_order_handling: "market_protection_param_required_nonzero"
    kill_switch_api: false
    expired_options_api: false
    instrument_master_url: "https://api.kite.trade/instruments"
  dhanhq_v2_6:
    python_sdk_latest: "dhanhq==2.3.0"
    order_ops: 10
    order_per_day_cap: 7000
    data_rps: 5
    data_per_day_cap: 100000
    quote_rps: 1
    quote_max_instruments: 1000
    option_chain_limit: "1_per_3s_and_10_unique_scrips_per_8s"
    ws_max_connections: 5
    ws_max_instruments_per_conn: 5000
    ws_max_depth: 200 # 20-depth: 50 inst/conn; 200-depth: 1 inst/conn
    static_ip_read_exempt: true
    static_ip_change_cooldown_days: 7
    official_totp_token_endpoint: "https://auth.dhan.co/app/generateAccessToken"
    token_validity_hours: 24
    market_order_handling: "auto_converted_to_limit_mpp"
    kill_switch_api: true
    kill_switch_endpoint: "POST https://api.dhan.co/v2/killswitch"
    expired_options_api: true
    cas_live_feed_ws: true
    instrument_master_url: "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
  fyers_v3:
    python_sdk_latest: "fyers-apiv3==3.3.0"
    order_ops: 10
    order_per_min_standard: 200
    order_per_min_prime: 500
    data_per_day_standard: 5000
    data_per_day_prime: 500000
    minute_limit_breach_lockout_count: 3 # >3 breaches/day blocks user for rest of day
    ws_max_symbols_standard: 100
    ws_max_symbols_prime: 5000
    ws_tbt_50_depth_symbols_standard: 1
    ws_tbt_50_depth_symbols_prime: 15
    static_ip_read_exempt: true
    token_expiry_ist: "06:30"
    market_order_handling: "auto_converted_to_limit_mpp"
    kill_switch_api: true
    kill_switch_endpoint: "POST /api/v3/killswitch/activate"
    expired_options_api: true
    instrument_master_url: "https://public.fyers.in/sym_details/NSE_CM_sym_master.json"
  angel_one_smartapi:
    python_sdk_latest: "smartapi-python==1.5.5"
    order_ops_combined: 9
    order_per_min: 500
    order_per_hour_per_endpoint: 1000
    quote_rps: 10
    historical_rps: 3
    historical_per_min: 180
    ws_max_connections: 3
    ws_max_instruments_per_conn: 1000
    ipv6_supported: false # IPv4 only as of Nov 2026 review
    static_ip_read_exempt: true
    official_totp_login_endpoint: "https://apiconnect.angelone.in/rest/auth/angelbroking/user/v1/loginByPassword"
    token_expiry_ist: "00:00"
    market_order_handling: "market_and_ioc_prohibited_for_algos"
    kill_switch_api: false
    expired_options_api: false
    instrument_master_url: "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
    scrip_master_strike_tick_scale_factor: 100
  upstox_v2_v3:
    python_sdk_latest: "upstox-python-sdk==2.31.0"
    order_ops_unregistered: 10
    order_ops_sebi_registered: 50
    order_per_min: 500
    order_per_30min: 2000
    data_rps: 50
    funds_maintenance_window_ist: ["00:00", "05:30"]
    ws_max_connections_normal: 2
    ws_max_connections_plus: 5
    ws_max_depth_normal: 5
    ws_max_depth_plus: 30 # full_d30: 50 indiv / 1500 combined
    ipv6_supported: true
    static_ip_api_endpoint: "PUT https://api.upstox.com/v2/user/ip"
    static_ip_update_invalidates_tokens: true
    read_only_analytics_token_available: true
    login_automation_allowed_by_tos: false # semi-automated manual approval only
    token_expiry_ist: "03:30"
    market_order_handling: "market_protection_param_minus1_or_1_to_25"
    kill_switch_api: true
    kill_switch_endpoint: "POST https://api.upstox.com/v2/user/kill-switch"
    kill_switch_cooldown_hours: 12
    expired_options_api: true
    instrument_master_url: "https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz"

nse_data_and_endpoints:
  website_scraping_permitted: false
  terms_of_use_url: "https://www.nseindia.com/static/nse-terms-of-use"
  unofficial_retired_endpoints:
    - "/api/quote-equity"
    - "/api/equity-stockIndices?index=SECURITIES IN F%26O"
  official_public_static_files:
    equity_master: "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    price_bands: "https://nsearchives.nseindia.com/content/equities/sec_list.csv"
    fo_market_lots: "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv"
    rss_announcements: "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"
    rss_corporate_actions: "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml"
  nse_data_analytics_domestic_annual_inr_excl_gst_effective_2026_04_01:
    non_display_cm_l1_single_site: 2390000
    non_display_cm_l2_single_site: 3290000
    non_display_cm_l3_single_site: 3450000
    non_display_cm_tbt_single_site: 5190000
    non_display_fo_l1_single_site: 2390000
    non_display_fo_l2_single_site: 3290000
    non_display_index_single_site: 460000
    delayed_15m_l1_single_site: 140000
    eod_cm_or_fo_single_site: 100000
    historical_trade_cm_or_fo_single_site: 110000
    corporate_data_realtime_single_site: 1060000
    corporate_data_eod_single_site: 500000

holiday_calendar:
  year_2026:
    official_published: true
    circulars: ["NSE/CMTR/71775", "NSE/FAOP/71777", "NSE/CMTR/72260"]
    weekday_holidays_all:
      - {date: "2026-01-15", name: "Maharashtra Municipal Corporation Elections (Ad-hoc)"}
      - {date: "2026-01-26", name: "Republic Day"}
      - {date: "2026-03-03", name: "Holi"}
      - {date: "2026-03-26", name: "Shri Ram Navami"}
      - {date: "2026-03-31", name: "Shri Mahavir Jayanti"}
      - {date: "2026-04-03", name: "Good Friday"}
      - {date: "2026-04-14", name: "Dr. Baba Saheb Ambedkar Jayanti"}
      - {date: "2026-05-01", name: "Maharashtra Day"}
      - {date: "2026-05-28", name: "Bakri Id"}
      - {date: "2026-06-26", name: "Muharram"}
      - {date: "2026-09-14", name: "Ganesh Chaturthi"}
      - {date: "2026-10-02", name: "Mahatma Gandhi Jayanti"}
      - {date: "2026-10-20", name: "Dussehra"}
      - {date: "2026-11-10", name: "Diwali-Balipratipada"}
      - {date: "2026-11-24", name: "Prakash Gurpurb Sri Guru Nanak Dev"}
      - {date: "2026-12-25", name: "Christmas"}
    remaining_after_2026_11_28:
      - {date: "2026-12-25", name: "Christmas"}
    muhurat_trading_2026:
      circular: "NSE/FAOP/76940"
      date: "2026-11-08"
      pre_open_entry_both: ["14:05", "14:10"]
      pre_open_entry_limit_only: ["14:10", "14:15"]
      pre_open_matching: ["14:15", "14:17"]
      pre_open_buffer: ["14:17", "14:20"]
      normal_market_fno_cts: ["14:20", "15:40"]
      cas_band_alignment_time: "15:15"
      trade_modification: ["14:20", "15:50"]
  year_2027:
    official_published: false
    status: "provisional_unverified_awaiting_dec_2026_nse_circular"
    provisional_weekday_holidays:
      - {date: "2027-01-26", name: "Republic Day"}
      - {date: "2027-03-10", name: "Id-Ul-Fitr"}
      - {date: "2027-03-22", name: "Holi"}
      - {date: "2027-03-26", name: "Good Friday"}
      - {date: "2027-04-14", name: "Dr. Baba Saheb Ambedkar Jayanti"}
      - {date: "2027-04-15", name: "Shri Ram Navami"}
      - {date: "2027-04-19", name: "Shri Mahavir Jayanti"}
      - {date: "2027-05-17", name: "Bakri Id"}
      - {date: "2027-06-16", name: "Muharram"}
      - {date: "2027-10-29", name: "Diwali Laxmi Pujan (Muhurat expected)"}

taxation:
  governing_statute_from_2026_04_01: "Income-tax Act, 2025"
  tax_year_label_current: "2026-27"
  pre_transition_loss_saving_section: "536(2)(m)-(n)"
  intraday_equity:
    classification: "speculative_business_income"
    act_2025_sections: ["66(31)", "26(3)", "113"]
    act_1961_sections: ["43(5)", "28", "73"]
    loss_setoff_scope: "speculative_profit_only"
    loss_carry_forward_years: 4
    stt_deductible: true
    stt_deduction_section_2025: "32(k)"
    stt_deduction_section_1961: "36(1)(xv)"
  fno_recognized_exchange:
    classification: "non_speculative_business_income"
    act_2025_sections: ["66(31)", "66(33)", "112"]
    act_1961_sections: ["43(5)(d)", "72"]
    loss_setoff_scope: "any_head_except_salary"
    loss_carry_forward_years: 8
    stt_deductible: true
  equity_delivery_capital_gains:
    stt_deductible: false
    stcg_rate_pct: 20.0 # Sec 196 (2025 Act) / Sec 111A (1961 Act)
  icai_turnover_rules:
    notional_value_used: false
    intraday_method: "sum_of_abs_trade_pnl"
    fno_method: "sum_of_abs_closed_trade_pnl_plus_option_sale_premium_counted_once"
    aggregate_across_all_brokers_and_segments: true
  thresholds_inr:
    books_of_account_turnover_ind_huf: 2500000 # Sec 62 / 44AA
    books_of_account_income_ind_huf: 250000
    tax_audit_standard: 10000000 # Sec 63 / 44AB (Rs 1 Cr)
    tax_audit_digital_cash_le_5pct_both_sides: 100000000 # Rs 10 Cr
    audit_report_form_2025_act: "Form 26"
    presumptive_turnover_standard: 20000000 # Sec 58 / 44AD (Rs 2 Cr)
    presumptive_turnover_digital_receipts_le_5pct: 30000000 # Rs 3 Cr
    presumptive_deemed_profit_digital_pct: 6.0
```
