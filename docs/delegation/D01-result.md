# D01 result — NSE trading holidays 2024 and 2025

Returned by the delegated agent on 2026-11-28 and entered into `config/nse_calendar_overrides.yaml`.

**Caveats from the agent:**
- **2025:** the base holiday list, the Budget-Saturday session and Muhurat are verified. Additional 2025 ad-hoc closures or DR-site live sessions were **not exhaustively audited**.
- **Circulars without direct URLs:** the ad-hoc 2024-01-22 and 2024-11-20 circulars were cross-referenced from other circulars.
- **2024 F&O Muhurat circular:** its ID is UNVERIFIED.

**Sources (NSE circulars):**
- **2024 base list (CM / F&O):** NSE/CMTR/59722, NSE/FAOP/59723 (2023-12-12).
- **2024-01-22 ad-hoc holiday:** NSE/CMTR/60338, NSE/FAOP/60337 (2024-01-19).
- **2024-01-20 Saturday live session:** NSE/MSD/60340 (2024-01-19), which superseded NSE/MSD/59999.
- **2024-03-02 DR switchover sessions:** NSE/MSD/60677 (2024-02-14).
- **2024-05-20 election holiday:** NSE/CMTR/61518, NSE/FAOP/61517 (2024-04-08).
- **2024-05-18 DR switchover sessions:** NSE/MSD/61893 (2024-05-07).
- **2024-11-01 Muhurat:** NSE/CMTR/64628 (2024-10-19).
- **2024-11-20 election holiday:** NSE/CMTR/64960, NSE/FAOP/64959 (2024-11-08).
- **2025 base list:** NSE/CMTR/65587, NSE/FAOP/65588 (2024-12-13).
- **2025-02-01 Budget Saturday session:** NSE/CMTR/65729, NSE/FAOP/65730 (2024-12-23).
- **2025-10-21 Muhurat:** NSE/CMTR/70319, NSE/FAOP/70320 (2025-09-22).

**Modelling notes:**
- Muhurat days (2024-11-01, 2025-10-21) are **holidays for the normal session** *and* carry a special session, so the calendar now allows a date to be both.
- 2024-03-02 and 2024-05-18 each had **two** short sessions (primary site, then DR site), so a date can carry several special sessions.
- The system never trades special sessions. In backtests they're skipped.
- Every weekday in both lists was checked against the actual day of the week, and the calendar now rejects a holiday that falls on a weekend.
