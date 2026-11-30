# Patterns in the confirmed flows of week 2026-W46

Exploratory and descriptive. Nothing below is a test decided in advance, and several signals were looked at, so an unusual value is a reason to read an account file, not a finding. A shared service is not a common owner, and simultaneity is not coordination.

## Fundings close in time

Pairs of confirmed funding transfers to two different accounts within 10 minutes: 5, among 45 funding transfers to 22 accounts.

Control: each transfer is given the time of a payout drawn at random among all the payouts the service made on the same network in the period (36756 payouts), 2,000 draws, seed 20261109. Mean 2.30 pairs; share of draws with at least 5 pairs: 0.089.

The observed count is ordinary for the service's rhythm.

| First transfer UTC | Account | Second transfer UTC | Account | Seconds apart |
| --- | --- | --- | --- | ---: |
| 2026-11-10 18:26:39 | [deesnutz](../../accounts/0x3cd65c7b05f1c6e39a1d254bd6073cdb51eb4347.md) | 2026-11-10 18:28:57 | [Mrs.Boto](../../accounts/0x30fccfe4333b5c65b93c665cd7b58657e909b0b4.md) | 138 |
| 2026-11-10 18:28:57 | [Mrs.Boto](../../accounts/0x30fccfe4333b5c65b93c665cd7b58657e909b0b4.md) | 2026-11-10 18:38:40 | [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 583 |
| 2026-11-12 01:03:18 | [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-12 01:03:46 | [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 28 |
| 2026-11-12 01:03:18 | [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-12 01:05:12 | [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 114 |
| 2026-11-12 23:13:55 | [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-12 23:20:36 | [0x9bff…9019](../../accounts/0x9bff705b9563e551fc14ab9fce94c2a86ce49019.md) | 401 |

## Identical amounts across accounts

No ChangeNOW-side amount is shared by two confirmed accounts.

Round amounts repeat by habit and prove nothing. An odd amount repeated to the unit across accounts would deserve a look.

## Accounts whose first trade ever comes after their first confirmed funding of the week, or less than a day before

| Account | First confirmed funding UTC | First trade ever UTC | Inflows USD | Trades in the week | Traded USD |
| --- | --- | --- | ---: | ---: | ---: |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-10 18:05:21 | 2026-11-11 00:55:54 | 1,253.18 | 1081 | 10,625.07 |
| [Culou](../../accounts/0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225.md) | 2026-11-15 13:40:23 | 2026-11-15 13:46:37 | 445.55 | 7 | 484.32 |
| [a15373](../../accounts/0xcd0b0ebb6c42c283171d23510b69b8016905862a.md) | 2026-11-09 23:23:06 | 2026-11-10 02:15:49 | 149.92 | 12 | 91.78 |
| [peskypelican9463](../../accounts/0xa13e15126f8ddbfdaa2785eb1c80a256ca4c0f81.md) | 2026-11-13 05:36:47 | 2026-11-12 11:08:22 | 29.47 | 2 | 2.77 |
| [Aj04rdFvosD3mMUEp](../../accounts/0x6f4593191696483b6eed118381c069cd8e0f42bc.md) | 2026-11-14 08:41:59 | 2026-11-14 15:57:11 | 22.31 | 85 | 283.67 |
| [0xe0ed…fa14](../../accounts/0xe0ed1d10d2eb0b441ce9397fd4956fe851e6fa14.md) | 2026-11-12 12:04:46 | 2026-11-12 12:11:10 | 19.71 | 12 | 6.78 |
| [0x2629…90b4](../../accounts/0x262929bdcdda6e1f87f50096b85acfa0ec2e90b4.md) | 2026-11-13 16:41:40 | 2026-11-13 16:44:19 | 18.89 | 2 | 4.02 |
| [Shookool](../../accounts/0x173028f5e608cfdb570370d789aca468b5f1f169.md) | 2026-11-15 14:31:23 | 2026-11-15 15:59:55 | 14.42 | 5 | 14.41 |
| [0x9bff…9019](../../accounts/0x9bff705b9563e551fc14ab9fce94c2a86ce49019.md) | 2026-11-12 23:20:36 | no trade | 0.09 | 0 | 0.00 |

9 of 22 funded accounts. A new account funded through a swap service is the ordinary way to arrive with assets held elsewhere, so this is a description, not a signal by itself.

## Trading in the day after a confirmed funding

| Account | Funding reached the wallet UTC | Funding USD | Minutes to the first trade | Trades in the next 24 h | Traded USD in the next 24 h | Largest market of that day | Day over |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 2026-11-09 00:51:55 | 245.89 | 55 | 140 | 30,059.26 | Bills vs. Vikings (2,992.37 USD) | yes |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 2026-11-09 01:13:13 | 1,257.22 | 34 | 140 | 30,059.26 | Bills vs. Vikings (2,992.37 USD) | yes |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 2026-11-12 01:05:16 | 112.53 | 12 | 124 | 29,893.90 | Israel x Iran ceasefire continues through November 15? (5,323.19 USD) | yes |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 2026-11-12 01:03:52 | 593.40 | 14 | 121 | 29,636.77 | Israel x Iran ceasefire continues through November 15? (5,323.19 USD) | yes |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | 2026-11-10 13:05:16 | 114.74 | 10 | 144 | 16,102.84 | Spread: Ohio (-1.5) (1,709.60 USD) | yes |
| [0x7834…c1d9](../../accounts/0x7834f11881e3ae13a52d288a8b1fb77e2c5bc1d9.md) | 2026-11-12 17:33:55 | 494.41 | 280 | 15 | 865.16 | Commanders vs. Giants (253.45 USD) | yes |
| [Culou](../../accounts/0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225.md) | 2026-11-15 13:41:22 | 445.55 | 5 | 4 | 445.00 | W15 Paris: Warda Ait el Bachir vs Sophie Martin AND M15 Santa Cruz: Guillermo Tunas vs Nicholas Van Aken AND Metz: Lenny Couturier vs Jonas Forejtek AND ATP World Tour Finals, John McEnroe Group: Alexander Zverev vs Rafael Jodar AND Montevideo: Nicolas Kicker vs Boris Arias AND Montevideo: Francisco Llanes vs Bruno Fernandez AND W15 São Carlos: Marie Mettraux vs Barbara Gatica AND Will CD Tenerife win on 2026-11-15? (200.00 USD) | no |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-12 23:14:09 | 18.45 | 1 | 22 | 362.52 | Counter-Strike: Axorfy Gaming vs MEIA NOITE - Map 2 Winner (88.30 USD) | yes |
| [francisukpoji](../../accounts/0x1b877a05a860e6d12e98f7aea08dae4c0ec7e870.md) | 2026-11-10 14:43:36 | 19.86 | 1277 | 27 | 348.13 | Bitcoin Up or Down - November 11, 9:30AM-9:35AM ET (64.62 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-12 02:06:06 | 18.27 | 2 | 10 | 290.23 | Counter-Strike: Axorfy Gaming vs MEIA NOITE - Map 2 Winner (88.30 USD) | yes |
| [Aj04rdFvosD3mMUEp](../../accounts/0x6f4593191696483b6eed118381c069cd8e0f42bc.md) | 2026-11-14 08:42:58 | 22.31 | 434 | 81 | 279.14 | Bitcoin Up or Down - November 15, 2:25AM-2:30AM ET (41.23 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-12 04:37:25 | 16.60 | 21 | 16 | 275.81 | Counter-Strike: Axorfy Gaming vs MEIA NOITE - Map 2 Winner (88.30 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-12 00:02:15 | 38.07 | 13 | 10 | 271.82 | Counter-Strike: Axorfy Gaming vs MEIA NOITE - Map 2 Winner (88.30 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-09 01:42:58 | 18.59 | 17 | 13 | 183.89 | Nuggets vs. Rockets AND Grizzlies vs. Raptors AND Spurs vs. Suns AND Pelicans vs. Warriors AND Lakers vs. Hawks AND Bills vs. Vikings AND Cavaliers vs. Hornets AND Wizards vs. Pistons AND Pacers vs. Mavericks (44.31 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-13 04:15:51 | 18.41 | 3 | 10 | 162.39 | Bitcoin Up or Down - November 12, 11:45PM-12:00AM ET (51.22 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-13 04:56:49 | 18.40 | 1 | 8 | 143.87 | Bitcoin Up or Down - November 12, 11:45PM-12:00AM ET (51.22 USD) | yes |
| [deesnutz](../../accounts/0x3cd65c7b05f1c6e39a1d254bd6073cdb51eb4347.md) | 2026-11-12 16:44:10 | 2.75 | 0 | 73 | 135.29 | Ethereum Up or Down - November 13, 9:25AM-9:30AM ET (4.01 USD) | yes |
| [celia-deux](../../accounts/0x653c73cbbaa0d5ce0582f0e4636290e6be014f3c.md) | 2026-11-11 23:49:30 | 42.85 | 73 | 132 | 134.00 | BNB Up or Down - November 12, 6:30PM-6:45PM ET (4.23 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-10 00:20:12 | 37.90 | 2 | 11 | 132.27 | Nuggets vs. Rockets AND Grizzlies vs. Raptors AND Spurs vs. Suns AND Pelicans vs. Warriors AND Lakers vs. Hawks AND Bills vs. Vikings AND Cavaliers vs. Hornets AND Wizards vs. Pistons AND Pacers vs. Mavericks (44.31 USD) | yes |
| [Mrs.Boto](../../accounts/0x30fccfe4333b5c65b93c665cd7b58657e909b0b4.md) | 2026-11-11 19:12:54 | 2.90 | 19 | 73 | 117.14 | Ethereum Up or Down - November 12, 11:45AM-11:50AM ET (3.93 USD) | yes |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-10 18:05:36 | 51.44 | 410 | 1 | 100.00 | Heat vs. Jazz (100.00 USD) | yes |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-10 18:38:52 | 917.98 | 377 | 1 | 100.00 | Heat vs. Jazz (100.00 USD) | yes |
| [a15373](../../accounts/0xcd0b0ebb6c42c283171d23510b69b8016905862a.md) | 2026-11-09 23:23:19 | 149.92 | 172 | 12 | 91.78 | Supreme Court overturns federal ban on home distilleries? (24.89 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-10 01:03:36 | 17.24 | 0 | 10 | 86.56 | Bitcoin Up or Down - November 10, 7:00PM-7:15PM ET (18.82 USD) | yes |
| [deesnutz](../../accounts/0x3cd65c7b05f1c6e39a1d254bd6073cdb51eb4347.md) | 2026-11-10 18:31:12 | 8.64 | 0 | 46 | 70.66 | Ethereum Up or Down - November 11, 8:20AM-8:25AM ET (3.87 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-10 01:30:46 | 15.08 | 2 | 9 | 70.37 | Bitcoin Up or Down - November 10, 7:00PM-7:15PM ET (18.82 USD) | yes |
| [celia-un](../../accounts/0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd.md) | 2026-11-11 23:29:21 | 87.68 | 93 | 68 | 64.94 | Solana Up or Down - November 11, 9:15PM-9:30PM ET (2.34 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-13 06:05:15 | 18.42 | 1 | 3 | 59.07 | Warriors vs. Spurs AND Bucks vs. Magic AND Thunder vs. Clippers AND Grizzlies vs. Pelicans AND Trail Blazers vs. Kings AND Hawks vs. Bulls AND Knicks vs. Pacers AND Jazz vs. Rockets AND Cavaliers vs. Heat (39.79 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-10 02:04:24 | 15.05 | 3 | 7 | 54.17 | Bitcoin Up or Down - November 10, 7:00PM-7:15PM ET (18.82 USD) | yes |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-12 01:03:31 | 156.32 | 1155 | 2 | 46.84 | Counter-Strike: Vitality vs MOUZ (BO3) - BLAST Rivals Playoffs (23.43 USD) | yes |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | 2026-11-12 01:15:39 | 127.44 | 1143 | 2 | 46.84 | Counter-Strike: Vitality vs MOUZ (BO3) - BLAST Rivals Playoffs (23.43 USD) | yes |
| [sanabana](../../accounts/0x0a245f6158497c9910c6a70ed5b4da9fae267669.md) | 2026-11-14 18:59:44 | 74.18 | 1 | 13 | 42.63 | XRP Up or Down - November 14, 4:05PM-4:10PM ET (4.59 USD) | no |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-14 00:40:10 | 39.75 | 14 | 1 | 39.79 | Warriors vs. Spurs AND Bucks vs. Magic AND Thunder vs. Clippers AND Grizzlies vs. Pelicans AND Trail Blazers vs. Kings AND Hawks vs. Bulls AND Knicks vs. Pacers AND Jazz vs. Rockets AND Cavaliers vs. Heat (39.79 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-10 02:38:55 | 14.46 | 3 | 5 | 39.70 | Bitcoin Up or Down - November 10, 7:00PM-7:15PM ET (18.82 USD) | yes |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | 2026-11-11 00:02:31 | 19.78 | 5 | 4 | 24.76 | Bitcoin Up or Down - November 10, 7:00PM-7:15PM ET (18.82 USD) | yes |
| [0x9dad…3bec](../../accounts/0x9dad7d8d0f33b1ccb5ee09bfc64d582f6e713bec.md) | 2026-11-10 06:56:21 | 25.63 | 1 | 5 | 18.27 | Will Boca Juniors win the 2026 Copa Sudamericana? (14.18 USD) | yes |
| [0xf121…5c84](../../accounts/0xf12150b001e05e5d943c8dddb08fcf804c8c5c84.md) | 2026-11-09 18:26:36 | 26.55 | 8 | 15 | 15.89 | Bitcoin Up or Down - November 10, 12:05AM-12:10AM ET (1.07 USD) | yes |
| [0xe0ed…fa14](../../accounts/0xe0ed1d10d2eb0b441ce9397fd4956fe851e6fa14.md) | 2026-11-12 12:04:46 | 19.71 | 6 | 12 | 6.78 | Bitcoin Up or Down - November 12, 7:15AM-7:20AM ET (2.98 USD) | yes |
| [0x2629…90b4](../../accounts/0x262929bdcdda6e1f87f50096b85acfa0ec2e90b4.md) | 2026-11-13 16:41:40 | 18.89 | 3 | 2 | 4.02 | Will the price of Bitcoin be above $70,000 on November 14? (2.01 USD) | yes |
| [txazLC5gYEPs](../../accounts/0x2d206ad823ad15829e79b28a3fee40e1bdd3ac61.md) | 2026-11-12 06:48:40 | 3.48 | 20 | 1 | 2.46 | Will Jensen Huang join a new company by December 31, 2026? (2.46 USD) | yes |

40 of 45 fundings were followed by at least one trade within a day. Trades come from the public activity feed, from the second the credit reached the wallet. Funding an account and then trading is what a funding is for. A row deserves a look when one market takes most of the money within minutes and the account had not traded before; even then it shows a decision made quickly, not what the trader knew.

## Redemptions in the day before a confirmed withdrawal

| Account | Withdrawal left the wallet UTC | Withdrawal USD | Redemptions in the 24 h before | Redeemed USD | Largest redeemed market |
| --- | --- | ---: | ---: | ---: | --- |
| [aosdijf](../../accounts/0x1963eabad7eb7499fb049ddebb96a8fd22179bfd.md) | 2026-11-13 16:42:48 | 909.85 | 1 | 14,369.76 | Will the price of Bitcoin be above $72,000 on November 12? (14,369.76 USD) |
| [0xe911…3d4e](../../accounts/0xe91171f655be1568e4c63f29663c0028649e3d4e.md) | 2026-11-15 15:02:56 | 1,018.72 | 101 | 6,302.85 | Will Querétaro FC win on 2026-09-05? (2,759.32 USD) |
| [yoooogo](../../accounts/0xa68e82763af3ef85188a44fce175145b084787d5.md) | 2026-11-10 23:23:40 | 53.68 | 23 | 3,572.98 | Dota 2: Xipto Esports vs PlayTime (BO3) - 1win Essence Play-in Group B (323.99 USD) |
| [yoooogo](../../accounts/0xa68e82763af3ef85188a44fce175145b084787d5.md) | 2026-11-11 00:09:55 | 26.85 | 23 | 3,572.98 | Dota 2: Xipto Esports vs PlayTime (BO3) - 1win Essence Play-in Group B (323.99 USD) |
| [abete325](../../accounts/0xfc10a85f137f0e322da43b88dcc04beea0fb1e87.md) | 2026-11-09 06:23:28 | 33.99 | 21 | 2,613.54 | Bitcoin Up or Down - November 8, 2:20AM-2:25AM ET (338.03 USD) |
| [qwerty555](../../accounts/0x6e2e604fa5ef34176e8396b523e90658cdb7d8a9.md) | 2026-11-11 15:38:25 | 20.76 | 6 | 1,272.36 | Will the highest temperature in Amsterdam be 9°C on November 10? (500.01 USD) |
| [yoooogo](../../accounts/0xa68e82763af3ef85188a44fce175145b084787d5.md) | 2026-11-15 13:57:52 | 74.01 | 426 | 1,237.87 | Avalanche vs. Canadiens (164.00 USD) |
| [sindrom](../../accounts/0xcc52c906925c27add8dedeb58b5586751c9e95b2.md) | 2026-11-11 16:23:37 | 30.00 | 13 | 1,090.52 | Bitcoin Up or Down - November 11, 2:30AM-2:35AM ET (278.19 USD) |
| [ahr99](../../accounts/0x04d99a3a3fae931907a7279ca4f600d331929890.md) | 2026-11-09 18:50:34 | 78.77 | 16 | 532.99 | Bitcoin Up or Down - November 8, 4:00PM-4:15PM ET (107.18 USD) |
| [Rastaaaad](../../accounts/0xa6b8103812d4a69d8e09a919b4f962e018e4347e.md) | 2026-11-14 22:13:43 | 29.99 | 16 | 98.83 | Hyperliquid Up or Down - November 14, 1:00PM-1:05PM ET (30.00 USD) |
| [Rastaaaad](../../accounts/0xa6b8103812d4a69d8e09a919b4f962e018e4347e.md) | 2026-11-14 18:38:11 | 29.99 | 15 | 94.38 | Hyperliquid Up or Down - November 14, 1:00PM-1:05PM ET (30.00 USD) |
| [titopss](../../accounts/0x67dc8f4be48f37ae0d3cf0d5e9334af6f1111896.md) | 2026-11-09 18:48:04 | 88.87 | 6 | 66.49 | CD Nacional vs. Académico de Viseu FC: CD Nacional O/U 1.5 (22.00 USD) |
| [Rastaaaad](../../accounts/0xa6b8103812d4a69d8e09a919b4f962e018e4347e.md) | 2026-11-13 18:03:22 | 0.68 | 9 | 29.79 | Hyperliquid Up or Down - November 12, 3:00PM-3:05PM ET (10.53 USD) |
| [celia-un](../../accounts/0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd.md) | 2026-11-11 23:47:27 | 43.98 | 26 | 7.90 | Bitcoin Up or Down - November 11, 8:15AM-8:30AM ET (1.54 USD) |
| [0xpm2](../../accounts/0x55db2644cbdccfdf7e4c8c9da8d606dd6992869f.md) | 2026-11-10 13:30:04 | 19.71 | 2 | 1.00 | Bitcoin Up or Down - November 9, 10:55PM-11:00PM ET (1.00 USD) |
| [0x1ec7…67ae](../../accounts/0x1ec727f6a96de6ea3c611288e741b6ed165067ae.md) | 2026-11-10 10:06:24 | 201.91 | 0 | 0.00 |  |
| [0x2ca3…b826](../../accounts/0x2ca33aa49856af17b9016d03213bf477124cb826.md) | 2026-11-11 13:35:30 | 4.94 | 2 | 0.00 | Counter-Strike: MOUZ vs G2 (BO3) - BLAST Rivals Group B (0.00 USD) |
| [0x4c34…9872](../../accounts/0x4c34c42c1580123db30e85057c629631ddc69872.md) | 2026-11-12 07:43:49 | 8.28 | 0 | 0.00 |  |
| [0x5e65…95c2](../../accounts/0x5e65f747254b90354896e04cb46e93bb25e295c2.md) | 2026-11-14 13:52:19 | 2.85 | 0 | 0.00 |  |
| [0x8299…c245](../../accounts/0x829999411a2d780180eb93ca9f0fa2695f39c245.md) | 2026-11-12 16:07:09 | 11.49 | 0 | 0.00 |  |
| [0x90b6…ba49](../../accounts/0x90b6790843a14c9733deb8d11cb3ef243636ba49.md) | 2026-11-10 15:04:13 | 29.76 | 0 | 0.00 |  |
| [0x924d…8392](../../accounts/0x924dd8f50dcabf79f299821b1433a2a7580b8392.md) | 2026-11-11 15:44:28 | 12.20 | 0 | 0.00 |  |
| [0x9e7c…2d36](../../accounts/0x9e7ca29f605c6570cf2959ca5579ff21cd112d36.md) | 2026-11-10 04:56:28 | 199.90 | 0 | 0.00 |  |
| [0x9e7c…2d36](../../accounts/0x9e7ca29f605c6570cf2959ca5579ff21cd112d36.md) | 2026-11-10 04:57:37 | 11.99 | 0 | 0.00 |  |
| [0x9e7c…2d36](../../accounts/0x9e7ca29f605c6570cf2959ca5579ff21cd112d36.md) | 2026-11-11 17:17:57 | 2,997.37 | 0 | 0.00 |  |
| [0x9ec1…d52d](../../accounts/0x9ec1ec0968faa966d2b7dccf2d0132281dd1d52d.md) | 2026-11-13 12:13:01 | 5.42 | 0 | 0.00 |  |
| [0xd459…cd02](../../accounts/0xd459a05e80568965b986758993ad758853f9cd02.md) | 2026-11-13 15:57:10 | 3.00 | 0 | 0.00 |  |
| [0xe8db…d259](../../accounts/0xe8dbea21153b25c7897b8d80550e1134db34d259.md) | 2026-11-10 09:39:18 | 12.78 | 0 | 0.00 |  |
| [0xe8db…d259](../../accounts/0xe8dbea21153b25c7897b8d80550e1134db34d259.md) | 2026-11-12 14:13:57 | 1.00 | 0 | 0.00 |  |
| [0xe915…9246](../../accounts/0xe9156ed010770b1a16a08fd3a6fe46ecc89e9246.md) | 2026-11-12 21:50:51 | 81.90 | 0 | 0.00 |  |
| [MximusSport](../../accounts/0x3991067e3bf33bbc681f03e441786107ec4b6ab7.md) | 2026-11-10 22:22:21 | 109.98 | 2 | 0.00 | Hersonissos 3: Ioannis Xilas vs Sergey Fomin (0.00 USD) |
| [NeverGaveUp](../../accounts/0x59a2f70ef0fdf6e5d0f393e25c2c9523914d5014.md) | 2026-11-15 09:01:35 | 109.98 | 0 | 0.00 |  |
| [OhioKAPU](../../accounts/0x5d8371075b59782af4529688a8d0e6a61585f632.md) | 2026-11-12 15:09:13 | 60.56 | 0 | 0.00 |  |
| [betjunkie](../../accounts/0x03bec60891f6397d7a9a2d101503c0496064f6d9.md) | 2026-11-11 17:45:27 | 35.89 | 0 | 0.00 |  |
| [dimetyh](../../accounts/0x051850342f0c650015b619f2aadc7207a5ff20c9.md) | 2026-11-11 00:14:49 | 99.45 | 0 | 0.00 |  |
| [favour11](../../accounts/0x515da46ffdd6e3180fd21be13a3307e389c136e1.md) | 2026-11-14 14:14:11 | 14.45 | 0 | 0.00 |  |
| [jaja5050](../../accounts/0x7c873c11e40ceaaba6385322d49f565b66659bd4.md) | 2026-11-13 21:46:43 | 107.85 | 0 | 0.00 |  |
| [kryptokaufmann](../../accounts/0xc4ea47f91515c6e4f4463d3d079f4fc16fd500d2.md) | 2026-11-10 12:40:58 | 62.38 | 0 | 0.00 |  |
| [qweqweqweqwe123123](../../accounts/0x9e95b223006e151ac405e2d8d5c8e9d684b1dff8.md) | 2026-11-15 05:24:01 | 44.73 | 0 | 0.00 |  |
| [testhaven](../../accounts/0x18b2f8461ebc52dfe0d3c6add373ad35b07324ef.md) | 2026-11-13 11:54:36 | 22.07 | 0 | 0.00 |  |

17 of 43 withdrawals came within a day after at least one redemption. A redemption is the payout of a resolved market, so this is the closest public trace of cashing out after a resolution. Withdrawing winnings is ordinary. Resolution times themselves are not read.

## Accounts with both a funding and a withdrawal through ChangeNOW in the week

| Account | Inflows USD | Outflows USD | Net flow USD |
| --- | ---: | ---: | ---: |
| [celia-un](../../accounts/0xb66692d8e19eccb5ccfae336f20b2bb4fc514abd.md) | 87.68 | 43.98 | 43.70 |

## One key behind several confirmed wallets

None among the confirmed accounts.

A key that owns two wallets is one key. Who holds it is not on the chain.

## Intermediate addresses used by more than one confirmed account

None. The service wallets, the collateral contracts and the bridge solver are shared by construction and are not counted.

An address that feeds or drains two accounts ties their funds, not their owners: it can be one person's wallet or a third party paying several people.

## Cross-chain paths

Confirmed events whose path crosses a bridge between two networks: 20 of 92. Their accounts: [0x1ec7…67ae](../../accounts/0x1ec727f6a96de6ea3c611288e741b6ed165067ae.md), [0x2ca3…b826](../../accounts/0x2ca33aa49856af17b9016d03213bf477124cb826.md), [0x90b6…ba49](../../accounts/0x90b6790843a14c9733deb8d11cb3ef243636ba49.md), [0xe911…3d4e](../../accounts/0xe91171f655be1568e4c63f29663c0028649e3d4e.md), [0xpm2](../../accounts/0x55db2644cbdccfdf7e4c8c9da8d606dd6992869f.md), [Aj04rdFvosD3mMUEp](../../accounts/0x6f4593191696483b6eed118381c069cd8e0f42bc.md), [Culou](../../accounts/0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225.md), [MximusSport](../../accounts/0x3991067e3bf33bbc681f03e441786107ec4b6ab7.md), [OhioKAPU](../../accounts/0x5d8371075b59782af4529688a8d0e6a61585f632.md), [Shookool](../../accounts/0x173028f5e608cfdb570370d789aca468b5f1f169.md), [aosdijf](../../accounts/0x1963eabad7eb7499fb049ddebb96a8fd22179bfd.md), [betjunkie](../../accounts/0x03bec60891f6397d7a9a2d101503c0496064f6d9.md), [favour11](../../accounts/0x515da46ffdd6e3180fd21be13a3307e389c136e1.md), [francisukpoji](../../accounts/0x1b877a05a860e6d12e98f7aea08dae4c0ec7e870.md), [peskypelican9463](../../accounts/0xa13e15126f8ddbfdaa2785eb1c80a256ca4c0f81.md), [testhaven](../../accounts/0x18b2f8461ebc52dfe0d3c6add373ad35b07324ef.md), [txazLC5gYEPs](../../accounts/0x2d206ad823ad15829e79b28a3fee40e1bdd3ac61.md), [vinivcs](../../accounts/0xa05301427d7ee8cdb6a4232e474f8df12337df9a.md).

## Sizes

| Measure | Value |
| --- | ---: |
| Confirmed events | 92 |
| Largest event USD | 1,499.01 |
| Median event USD | 29.99 |
| Events under 100 USD | 70 |
| Events of 1,000 USD or more | 3 |

## Not measured here

- Resolution times of the markets. Redemptions before a withdrawal are shown above instead.
- Size of positions relative to each market's volume.
- A control group of Polymarket accounts funded by other routes. The base rates above come from the ChangeNOW population only, so they describe the service's rhythm, not Polymarket's.

## Accounts to read first

| Account | Why it comes first | Gross USD |
| --- | --- | ---: |
| [0x9e7c…2d36](../../accounts/0x9e7ca29f605c6570cf2959ca5579ff21cd112d36.md) | among the largest confirmed volumes | 3,209.26 |
| [pykue](../../accounts/0xa45fd80cebd05390a9155c7f61b8b7b91890d6cb.md) | funded within minutes of another confirmed account; among the largest confirmed volumes | 2,323.78 |
| [happymarvin](../../accounts/0x571a186d5304689a4baf0f1bec049c401206bab0.md) | funded within minutes of another confirmed account; among the largest confirmed volumes | 1,253.18 |
| [0xe911…3d4e](../../accounts/0xe91171f655be1568e4c63f29663c0028649e3d4e.md) | among the largest confirmed volumes | 1,018.72 |
| [aosdijf](../../accounts/0x1963eabad7eb7499fb049ddebb96a8fd22179bfd.md) | among the largest confirmed volumes | 909.85 |
| [0x7834…c1d9](../../accounts/0x7834f11881e3ae13a52d288a8b1fb77e2c5bc1d9.md) | among the largest confirmed volumes | 494.41 |
| [Culou](../../accounts/0xa3188a1bc934e3aa1aaf07fbfd2ac6fcf61ee225.md) | among the largest confirmed volumes | 445.55 |
| [0xeecd…4fef](../../accounts/0xeecdff72e1907135212485ea28b64874ff744fef.md) | funded within minutes of another confirmed account; among the largest confirmed volumes | 324.47 |
| [testhaven](../../accounts/0x18b2f8461ebc52dfe0d3c6add373ad35b07324ef.md) | among the largest confirmed volumes | 242.21 |
| [0x1ec7…67ae](../../accounts/0x1ec727f6a96de6ea3c611288e741b6ed165067ae.md) | among the largest confirmed volumes | 201.91 |

The order is by size. It carries no accusation.
