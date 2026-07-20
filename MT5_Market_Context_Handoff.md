# MT5 Market Context & Direction Engine — Project Handoff

## 1. Tujuan Dokumen

Dokumen ini dibuat untuk memindahkan konteks pembahasan dari ChatGPT ke environment development di VSCode.

Target proyek:

- Mengambil data market dari MetaTrader 5 menggunakan Python.
- Menyusun market context yang cukup lengkap untuk dianalisis oleh AI atau rule-based engine.
- Menghindari keputusan arah market yang hanya bergantung pada market structure.
- Mendeteksi perubahan arah lebih awal tanpa terlalu mudah tertipu noise.
- Menyediakan format data terstruktur untuk backtest, live analysis, dan feedback-driven learning.

Dokumen ini harus diperlakukan sebagai **project context**, bukan sebagai spesifikasi final yang tidak boleh diubah.

---

## 2. Latar Belakang

Masalah utama yang ingin diselesaikan:

> Market structure sering terlambat mengonfirmasi perubahan arah.

Contoh:

- Struktur H1 masih bullish.
- Harga saat ini sudah bergerak bearish dengan momentum kuat.
- Sistem yang hanya membaca `H1 bullish` berpotensi terus mencari buy.
- Pada kenyataannya market mungkin sedang:
  - melakukan pullback dalam,
  - masuk fase distribusi,
  - mengalami bearish transition,
  - atau mulai reversal.

Kesalahan desain yang harus dihindari:

```text
Market structure bullish = harga berikutnya pasti naik
```

Interpretasi yang benar:

```text
Market structure menjelaskan struktur yang sudah terbentuk.
Market structure bukan prediksi pasti untuk candle berikutnya.
```

---

## 3. Prinsip Utama Sistem

Sistem tidak boleh menghasilkan satu label sederhana seperti:

```json
{
  "trend": "bullish"
}
```

Sistem harus memisahkan:

1. **External structure**
2. **Internal structure**
3. **Current price leg**
4. **Momentum**
5. **Volatility**
6. **Trend health**
7. **Market location**
8. **Execution condition**
9. **Risk and account condition**

Contoh output yang lebih benar:

```json
{
  "external_structure": "bullish",
  "internal_structure": "bearish",
  "current_leg": "bearish_pullback",
  "momentum": "strong_bearish",
  "market_state": "TRANSITION_TO_BEARISH",
  "entry_bias": "wait",
  "allow_buy": false,
  "allow_sell": false
}
```

---

# 4. Data yang Perlu Diambil dari MetaTrader 5

## 4.1 Metadata Market

Wajib diambil:

```text
symbol
broker
server
broker_time
utc_time
timezone_offset
day_of_week
trading_session
```

Contoh:

```json
{
  "symbol": "XAUUSD",
  "broker": "XM",
  "broker_time": "2026-07-20T18:35:00",
  "utc_time": "2026-07-20T15:35:00Z",
  "timezone_offset": "+03:00",
  "session": "New York"
}
```

Waktu broker penting karena analisis sesi Asia, London, dan New York tidak boleh hanya mengandalkan jam lokal komputer.

---

## 4.2 Candle Multi-Timeframe

Timeframe minimum:

| Timeframe | Fungsi |
|---|---|
| D1 | Struktur besar dan daily context |
| H4 | Major trend dan key level |
| H1 | Intraday external structure |
| M15 | Current leg dan internal structure |
| M5 | Setup dan momentum |
| M1 | Execution timing |

Kolom candle:

```text
timestamp
open
high
low
close
tick_volume
real_volume
spread
```

Pisahkan candle yang sudah close dan candle yang masih berjalan:

```json
{
  "closed_candles": [],
  "forming_candle": {
    "open": 2413.20,
    "high": 2414.10,
    "low": 2413.00,
    "close": 2413.65,
    "seconds_remaining": 18
  }
}
```

Jangan mencampur keduanya karena indikator pada forming candle masih dapat berubah.

Rekomendasi jumlah data lokal:

```text
D1  : 150–250 candle
H4  : 250–500 candle
H1  : 500–1.000 candle
M15 : 500–1.500 candle
M5  : 500–2.000 candle
M1  : 500–3.000 candle
```

Tidak semua candle harus dikirim ke AI setiap update. Simpan penuh secara lokal, lalu kirim ringkasan dan window candle terbaru.

---

## 4.3 Tick dan Harga Real-Time

Wajib:

```text
bid
ask
mid_price
spread_points
spread_price
last_price
tick_time
```

Untuk scalping, tambahkan tick beberapa menit terakhir:

```text
timestamp_milliseconds
bid
ask
last
volume
flags
```

Ringkasan tick yang lebih berguna daripada raw tick:

```text
tick_count
average_spread
maximum_spread
up_ticks
down_ticks
tick_imbalance
price_change
price_velocity
spike_count
```

Contoh:

```json
{
  "window_seconds": 60,
  "tick_count": 428,
  "avg_spread_points": 23.4,
  "max_spread_points": 41,
  "price_change": 0.82,
  "up_ticks": 246,
  "down_ticks": 182,
  "tick_imbalance": 0.1495
}
```

---

## 4.4 Symbol Specification

Karakteristik XAUUSD berbeda antarbroker.

Ambil:

```text
digits
point
tick_size
tick_value
contract_size
minimum_lot
maximum_lot
lot_step
stops_level
freeze_level
swap_long
swap_short
margin_initial
trade_mode
```

Ini diperlukan untuk menghindari ambiguitas istilah pip, point, tick, dan jarak SL/TP.

---

## 4.5 Account State

Ambil:

```text
balance
equity
floating_profit
used_margin
free_margin
margin_level
leverage
daily_profit_loss
daily_drawdown
maximum_drawdown
open_risk
total_lot_exposure
```

Market analysis tidak boleh dipisahkan dari risk state akun.

Contoh:

```json
{
  "balance": 1000,
  "equity": 962,
  "free_margin": 824,
  "margin_level_pct": 696,
  "daily_pnl": -38,
  "daily_drawdown_pct": 3.8,
  "open_risk_pct": 2.4
}
```

---

## 4.6 Posisi dan Pending Order

Posisi aktif:

```text
ticket
symbol
position_type
lot
entry_price
current_price
stop_loss
take_profit
open_time
unrealized_profit
swap
commission
magic_number
comment
```

Pending order:

```text
order_type
entry_price
lot
stop_loss
take_profit
expiration
distance_from_current_price
```

Sistem tidak boleh memberi rekomendasi entry baru tanpa mengetahui exposure yang sudah aktif.

---

## 4.7 Trade History

Minimal 50–200 transaksi terbaru.

Ambil:

```text
entry_time
exit_time
side
entry_price
exit_price
lot
stop_loss
take_profit
profit
commission
swap
holding_duration
magic_number
exit_reason
strategy_signal
```

Tambahkan fitur evaluasi:

```text
MAE
MFE
spread_at_entry
slippage
market_regime
session
entry_reason
exit_reason
```

Contoh:

```json
{
  "trade_id": 18273,
  "side": "SELL",
  "entry": 2418.20,
  "exit": 2415.40,
  "profit": 28.0,
  "mae": -0.70,
  "mfe": 3.40,
  "session": "London_NewYork_Overlap",
  "regime": "high_volatility_downtrend",
  "entry_reason": [
    "CCI_cross_below_100",
    "SAR_above_price",
    "M15_internal_bearish"
  ],
  "exit_reason": "take_profit"
}
```

Profit/loss saja tidak cukup untuk feedback-driven learning.

---

# 5. Market Structure Design

## 5.1 External Structure

External structure adalah struktur besar pada H4/H1.

Data:

```text
major_swing_high
major_swing_low
protected_high
protected_low
external_BOS
external_CHOCH
external_trend
```

Penggunaan:

- Menentukan konteks utama.
- Menentukan major invalidation.
- Bukan trigger entry langsung.

---

## 5.2 Internal Structure

Internal structure dibaca pada M15/M5/M1.

Data:

```text
internal_swing_high
internal_swing_low
internal_BOS
internal_CHOCH
current_leg
micro_trend
```

Contoh kondisi:

```text
H1 external structure: bullish
M15 internal structure: bearish
M5 momentum: bearish
```

Interpretasi:

```text
Market masih bullish secara besar,
tetapi sedang bergerak bearish secara aktual.
Buy agresif harus dihindari.
```

---

## 5.3 Protected Swing

Dalam bullish trend, protected low adalah low yang menjadi asal impuls yang berhasil menghasilkan higher high atau bullish BOS.

Dalam bearish trend, protected high adalah high yang menjadi asal impuls yang berhasil menghasilkan lower low atau bearish BOS.

State berdasarkan jarak ke protected swing:

```text
> 2 ATR       = relatif aman
1–2 ATR       = waspada
0.5–1 ATR     = defensive
< 0.5 ATR     = jangan agresif mengikuti tren lama
close beyond  = invalidation candidate
```

Formula:

```python
distance_to_protected_low_atr = (
    current_price - protected_low
) / atr
```

---

# 6. Market State Model

Jangan hanya menggunakan bullish/bearish.

Gunakan state berikut:

```text
BULLISH_CONTINUATION
BULLISH_PULLBACK
BEARISH_CONTINUATION
BEARISH_PULLBACK
TRANSITION_TO_BULLISH
TRANSITION_TO_BEARISH
RANGE
UNCERTAIN
```

Contoh:

```json
{
  "H1_structure": "bullish",
  "M15_structure": "bearish",
  "M5_momentum": "strong_bearish",
  "market_state": "BULLISH_PULLBACK",
  "confidence": 0.68
}
```

Jika tekanan bearish membesar:

```json
{
  "market_state": "TRANSITION_TO_BEARISH",
  "confidence": 0.76
}
```

---

# 7. Fitur Responsif untuk Mengatasi Lag Market Structure

## 7.1 Candle Displacement

Hitung:

```python
body = abs(close - open)
candle_range = high - low

body_to_range = body / candle_range
displacement_ratio = candle_range / atr
close_location = (close - low) / candle_range
```

Bearish displacement candidate:

```text
close < open
body_to_range > 0.65
displacement_ratio > 1.2
close_location < 0.25
```

Bullish displacement candidate:

```text
close > open
body_to_range > 0.65
displacement_ratio > 1.2
close_location > 0.75
```

Threshold ini hanya baseline awal dan harus dikalibrasi melalui backtest.

---

## 7.2 Velocity

Formula sederhana:

```python
velocity = (close_now - close_n_bars_ago) / n
```

Normalized velocity:

```python
normalized_velocity = (
    close_now - close_n_bars_ago
) / atr
```

Interpretasi awal:

```text
> +1.0 ATR dalam 5 candle = bullish kuat
-0.3 sampai +0.3 ATR      = netral
< -1.0 ATR dalam 5 candle = bearish kuat
```

---

## 7.3 Acceleration

```python
acceleration = velocity_now - velocity_previous
```

Tujuan:

- Menilai apakah momentum bertambah kuat.
- Mendeteksi perubahan tekanan sebelum major structure break.

---

## 7.4 Efficiency Ratio

```python
net_change = abs(close_now - close_n_bars_ago)

total_movement = sum(
    abs(close[i] - close[i - 1])
    for i in range(...)
)

efficiency_ratio = net_change / total_movement
```

Interpretasi kasar:

```text
0.00–0.25 = choppy
0.25–0.50 = mixed
0.50–1.00 = directional
```

---

## 7.5 Trend Health

Bullish trend mulai melemah jika:

- Gagal membuat higher high.
- Breakout high tidak dapat bertahan.
- Harga kembali close di bawah breakout.
- Bullish impulse semakin pendek.
- Bearish pullback semakin dalam.
- Naik lambat, turun cepat.
- Internal higher low ditembus.
- Tick volume lebih kuat saat turun.

Contoh perbandingan:

```text
Impulse naik sebelumnya: 12 dolar
Impulse naik terbaru:     5 dolar

Pullback sebelumnya:       4 dolar
Pullback terbaru:          9 dolar
```

Feature:

```python
impulse_weakening = current_impulse < previous_impulse
pullback_deepening = current_pullback > previous_pullback
```

Output:

```json
{
  "trend_health": "weakening",
  "reversal_risk": "elevated"
}
```

---

# 8. Directional Score

Jangan gunakan aturan tunggal:

```text
H1 bullish -> BUY
```

Gunakan skor gabungan.

Contoh komponen:

| Komponen | Range Score |
|---|---:|
| External structure | -2 sampai +2 |
| Internal structure | -2 sampai +2 |
| Displacement | -2 sampai +2 |
| Velocity | -2 sampai +2 |
| Acceleration | -1 sampai +1 |
| Tick imbalance | -1 sampai +1 |
| Trend health | -2 sampai +2 |
| Market location | -2 sampai +2 |
| Spread condition | -1 sampai +1 |
| Session quality | -1 sampai +1 |

Contoh:

```python
score = 0

score += external_structure_score
score += internal_structure_score
score += displacement_score
score += velocity_score
score += acceleration_score
score += tick_imbalance_score
score += trend_health_score
score += location_score
score += spread_score
score += session_score
```

Klasifikasi awal:

```python
if score >= 5:
    state = "STRONG_BULLISH"
elif score >= 2:
    state = "WEAK_BULLISH"
elif score > -2:
    state = "NEUTRAL_TRANSITION"
elif score > -5:
    state = "WEAK_BEARISH"
else:
    state = "STRONG_BEARISH"
```

Bobot dan threshold tidak boleh dianggap final. Semuanya harus diuji.

---

# 9. Early Warning vs Confirmation

Sistem harus memisahkan peringatan awal dan izin entry.

## 9.1 Early Warning

Trigger contoh:

- Internal structure berbalik.
- Velocity berlawanan dengan external trend.
- Displacement kuat muncul.
- Continuation gagal.
- Harga mendekati protected swing.
- Trend health melemah.

Output:

```json
{
  "warning": "bullish_structure_under_pressure",
  "action": "disable_new_buys"
}
```

Peringatan awal bukan sinyal sell.

---

## 9.2 Confirmation

Sell baru dapat diizinkan jika:

- Internal BOS bearish.
- Retest gagal.
- Momentum bearish bertahan.
- Harga gagal reclaim level penting.
- Spread dan volatilitas masih layak.
- Risk state akun memungkinkan.

Output:

```json
{
  "transition_confirmed": true,
  "action": "allow_sell_setup"
}
```

---

# 10. Hysteresis dan Anti-Flip-Flop

Sistem real-time mudah berubah state karena noise M1.

Jangan gunakan:

```text
score > 0 = bullish
score < 0 = bearish
```

Gunakan threshold berbeda:

```text
Masuk bearish jika score <= -5
Keluar bearish jika score >= -1
```

Tambahkan persistence:

```python
bearish_confirmed = bearish_score <= -5 for 3 closed_candles
```

Alternatif:

```python
bearish_confirmed = (
    bearish_signal_count_last_5_bars >= 3
)
```

Tujuan:

- Tidak terlalu mudah berubah state.
- Tetap cukup cepat mendeteksi perubahan nyata.

---

# 11. Multi-Timeframe Hierarchy

Gunakan hierarki:

```text
H4 / H1
External structure, major levels, protected swing
        ↓
M15
Current leg, pullback, transition, internal structure
        ↓
M5
Momentum, displacement, volatility, setup quality
        ↓
M1 / Tick
Execution timing, spread, micro-momentum
```

Contoh logic:

```text
H1 bullish + M15 bullish + M5 bullish
=> cari buy setup

H1 bullish + M15 bearish + M5 bearish
=> jangan buy; tunggu pullback selesai

H1 bullish + M15 bearish kuat + protected low terancam
=> transition warning

Protected low pecah + retest gagal
=> bearish reversal confirmation

H1 bullish + M15 bearish + M5 bullish reversal di support
=> calon bullish continuation
```

---

# 12. Recommended Output Schema

```json
{
  "metadata": {
    "symbol": "XAUUSD",
    "broker": "XM",
    "broker_time": "2026-07-20T18:35:00",
    "utc_time": "2026-07-20T15:35:00Z",
    "session": "New York"
  },

  "market": {
    "bid": 2413.62,
    "ask": 2413.86,
    "spread_points": 24,
    "daily_open": 2408.20,
    "previous_day_high": 2421.50,
    "previous_day_low": 2397.40
  },

  "structure": {
    "external": "bullish",
    "internal": "bearish",
    "current_leg": "bearish_pullback",
    "protected_low": 3315.20,
    "distance_to_protected_low_atr": 0.72
  },

  "momentum": {
    "direction": "bearish",
    "velocity_atr_5bars": -1.24,
    "acceleration": -0.41,
    "efficiency_ratio": 0.71
  },

  "displacement": {
    "bearish_count_last_5": 2,
    "bullish_count_last_5": 0,
    "largest_range_atr": 1.55
  },

  "trend_health": {
    "bullish_impulse_weakening": true,
    "pullback_deepening": true,
    "failed_higher_high": true,
    "status": "weakening"
  },

  "market_state": {
    "name": "TRANSITION_TO_BEARISH",
    "confidence": 0.76,
    "directional_score": -6.5
  },

  "execution": {
    "allow_buy": false,
    "allow_sell": false,
    "action": "wait_for_bearish_confirmation"
  },

  "account": {
    "balance": 1000,
    "equity": 962,
    "daily_drawdown_pct": 3.8,
    "open_risk_pct": 2.4
  },

  "positions": [],
  "pending_orders": [],
  "upcoming_events": []
}
```

---

# 13. Suggested Python Architecture

Rekomendasi struktur folder:

```text
mt5_market_engine/
│
├── main.py
├── config.py
├── requirements.txt
├── README.md
│
├── mt5_client/
│   ├── __init__.py
│   ├── connection.py
│   ├── market_data.py
│   ├── account_data.py
│   ├── positions.py
│   └── history.py
│
├── features/
│   ├── __init__.py
│   ├── candle_features.py
│   ├── volatility.py
│   ├── momentum.py
│   ├── displacement.py
│   ├── market_structure.py
│   ├── trend_health.py
│   ├── tick_features.py
│   └── session_features.py
│
├── engine/
│   ├── __init__.py
│   ├── state_classifier.py
│   ├── directional_score.py
│   ├── transition_detector.py
│   ├── hysteresis.py
│   └── decision_engine.py
│
├── storage/
│   ├── __init__.py
│   ├── sqlite_store.py
│   ├── json_exporter.py
│   └── trade_journal.py
│
├── schemas/
│   ├── __init__.py
│   ├── market_snapshot.py
│   ├── trade_record.py
│   └── engine_output.py
│
├── tests/
│   ├── test_market_structure.py
│   ├── test_momentum.py
│   ├── test_transition_detector.py
│   └── test_hysteresis.py
│
└── output/
    ├── latest_snapshot.json
    ├── market_history.jsonl
    └── trade_history.jsonl
```

---

# 14. Suggested Development Order

## Phase 1 — Data Collection

Implementasikan:

1. MT5 connection.
2. Symbol specification.
3. Candle multi-timeframe.
4. Bid, ask, spread.
5. Account state.
6. Open positions.
7. Trade history.
8. JSON snapshot.

Target akhir:

```text
Python dapat menghasilkan latest_snapshot.json
```

---

## Phase 2 — Core Features

Implementasikan:

1. ATR.
2. Candle body/range.
3. Velocity.
4. Acceleration.
5. Efficiency ratio.
6. Displacement.
7. Swing detection.
8. Internal/external structure.
9. Protected swing.

---

## Phase 3 — State Engine

Implementasikan:

1. Directional score.
2. Market state classifier.
3. Early warning.
4. Confirmation logic.
5. Hysteresis.
6. Persistence validation.

---

## Phase 4 — Evaluation

Tambahkan:

1. Historical replay.
2. Backtest per state.
3. Confusion matrix arah.
4. Precision/recall untuk transition.
5. MAE/MFE analysis.
6. Performance per session.
7. Performance per volatility regime.
8. Parameter calibration.

---

## Phase 5 — Feedback-Driven Learning

Simpan setiap keputusan:

```text
market_snapshot
state_prediction
entry_decision
actual_future_move
trade_result
user_feedback
error_category
```

Contoh error category:

```text
false_bullish
false_bearish
late_transition
premature_transition
range_misclassified
spread_too_high
news_spike
risk_rejection
```

Tujuan:

- Menilai apakah feature dan threshold efektif.
- Menyesuaikan bobot berdasarkan data.
- Bukan membuat sistem "belajar" dari profit/loss secara buta.

---

# 15. Important Design Warnings

## Jangan melakukan ini

```text
H1 bullish => buy
M15 bearish => sell
CCI > 100 => buy
CCI < -100 => sell
```

Satu indikator atau satu timeframe tidak cukup.

## Jangan overfit

Jangan terus menambah filter hanya karena beberapa trade kalah.

Setiap feature baru harus menjawab:

```text
Masalah apa yang diselesaikan?
Apakah meningkatkan precision?
Apakah meningkatkan recall?
Apakah hasilnya konsisten di data out-of-sample?
```

## Jangan menggunakan forming candle sebagai confirmation utama

Confirmation sebaiknya menggunakan closed candle, kecuali modul execution memang dirancang khusus membaca tick/live candle.

## Jangan menganggap market state sebagai sinyal entry

Market state hanya konteks.

Entry membutuhkan:

```text
context
setup
trigger
risk approval
execution condition
```

---

# 16. Open Questions

Hal-hal berikut belum diputuskan:

1. Symbol final:
   - XAUUSD saja?
   - Multi-symbol?

2. Mode sistem:
   - Analysis only?
   - Alert?
   - Semi-auto?
   - Full auto execution?

3. Timeframe entry:
   - M1?
   - M5?
   - Kombinasi M1 dan tick?

4. Strategi inti:
   - CCI + Parabolic SAR + HiLo?
   - Pure price action?
   - Hybrid?

5. Definisi swing:
   - Fractal fixed bars?
   - ZigZag?
   - ATR-adaptive?
   - Prominence-based?

6. Horizon prediksi:
   - 1 candle?
   - 5 candle?
   - Sampai level tertentu?
   - Berdasarkan ATR?

7. Objective metric:
   - Direction accuracy?
   - Trade expectancy?
   - Drawdown reduction?
   - Precision transition detection?
   - Risk-adjusted return?

8. News source:
   - MT5 economic calendar?
   - External API?
   - Manual CSV?

9. Storage:
   - JSONL?
   - SQLite?
   - PostgreSQL?
   - Parquet?

10. Refresh interval:
   - Per tick?
   - Per second?
   - Per closed candle?

---

# 17. Instructions for the VSCode Agent

Gunakan konteks berikut ketika melanjutkan proyek:

```text
Bangun sistem modular.
Pisahkan data collection, feature engineering, market state, dan decision logic.
Jangan langsung membuat execution bot.
Mulai dari data integrity dan reproducible snapshot.
Semua threshold harus configurable.
Semua state transition harus dapat dijelaskan.
Setiap output harus menyertakan alasan dan feature contribution.
Hindari black-box decision sebelum baseline rule-based selesai.
Gunakan type hints, dataclass atau Pydantic, logging, dan unit test.
```

Output keputusan sebaiknya explainable:

```json
{
  "market_state": "TRANSITION_TO_BEARISH",
  "confidence": 0.76,
  "reasons": [
    "M15 internal BOS bearish",
    "M5 bearish velocity -1.24 ATR",
    "two bearish displacement candles",
    "bullish impulse weakening",
    "price within 0.72 ATR of protected low"
  ],
  "invalidations": [
    "M5 close above last internal swing high",
    "directional score rises above -1"
  ]
}
```

---

# 18. Immediate Next Task

Langkah berikutnya yang direkomendasikan:

1. Buat koneksi Python ke MetaTrader 5.
2. Ambil candle M1, M5, M15, H1, H4, D1.
3. Ambil tick, bid, ask, spread, dan symbol specification.
4. Ambil account, position, order, dan history.
5. Validasi timezone dan candle ordering.
6. Export ke `latest_snapshot.json`.
7. Setelah data stabil, implementasikan feature engineering.

Jangan mulai dari AI model atau signal engine sebelum snapshot data terbukti benar.
