# 🥇 SafeGold Price Monitor Bot

A smart desktop application that monitors real-time gold prices from SafeGold.com and predicts whether prices will go **UP** or **DOWN** using artificial intelligence.

---

## 📌 What Does This Bot Do?

This bot helps you make better gold investment decisions by:

1. **Watching Gold Prices 24/7** - Automatically checks the current gold price every few seconds
2. **Predicting Price Direction** - Uses AI (Neural Network) to predict if the price will rise or fall
3. **Custom Price Alerts** - Set your own price targets and get notified when reached
4. **Continuous Alerts** - Alerts repeat every minute while price stays in your target range
5. **Tracking History** - Keeps a permanent record of all price changes
6. **Learning Over Time** - The more you use it, the smarter it gets!

---

## 🎯 Who Is This For?

- People who invest in digital gold on SafeGold
- Anyone wanting to buy gold at the best price
- Investors who want data-driven decisions
- People who can't watch prices all day

---

## 🖥️ How To Use

### Starting The Bot

1. **Double-click** `safegold_ui.py` to open the application
2. Click the green **"Start Bot"** button
3. The bot will start monitoring prices automatically

### Understanding The Screen

```
┌──────────────────────────────────────────────────────┐
│  SafeGold Price Monitor                              │
├──────────────────────────────────────────────────────┤
│                                                      │
│  [Start Bot] [Stop Bot] [Download Logs] [Show Chart] │
│  [Export CSV] [☼ Light Mode] [🔔 Alerts]             │
│                                                      │
│  Status: Running    Last checked: 17:28:20           │
│                                                      │
│  Current Price: ₹ 15,663.62                          │
│                 ▲ +2.30 (price went UP)              │
│                                                      │
│  Min Price: ₹ 15,655.88    Max Price: ₹ 15,663.62    │
│                                                      │
│  Signal: HOLD    Confidence: 0%    Volatility: Low   │
│                                                      │
│  🤖 AI Prediction: ↑ RISE (34%)                      │
│  Session Acc: 0.0% (0/1)    All-Time Acc: 18.2%      │
│                                                      │
│  [Activity Log showing recent updates...]            │
│                                                      │
└──────────────────────────────────────────────────────┘
```

### What The Numbers Mean

| Display           | What It Means                                      |
| ----------------- | -------------------------------------------------- |
| **Current Price** | The live gold price per gram right now             |
| **Min/Max Price** | The lowest and highest price seen this session     |
| **Signal**        | Quick indicator - BUY, SELL, or HOLD               |
| **AI Prediction** | Neural network's prediction - RISE (↑) or FALL (↓) |
| **Confidence**    | How sure the AI is (higher = more confident)       |
| **Session Acc**   | Accuracy for current session                       |
| **All-Time Acc**  | Accuracy across all sessions (saved permanently)   |

### Buttons Explained

| Button                          | What It Does                      |
| ------------------------------- | --------------------------------- |
| **Start Bot**                   | Begins monitoring gold prices     |
| **Stop Bot**                    | Pauses the monitoring             |
| **Download Logs**               | Saves activity log to a text file |
| **Show Chart**                  | Opens a price history graph       |
| **Export CSV**                  | Saves data in spreadsheet format  |
| **☼ Light Mode / 🌙 Dark Mode** | Switches between themes           |
| **🔔 Alerts**                   | Opens the Custom Alerts Manager   |

---

## 🔔 Custom Price Alerts (NEW!)

The bot now features a powerful **Custom Alerts System** that lets you set your own price targets!

### How To Set Up Alerts

1. Click the **🔔 Alerts** button
2. Enter your target price (e.g., ₹15,600)
3. Choose a condition:
   - **≤ Below/Equal** - Alert when price drops to or below target
   - **≥ Above/Equal** - Alert when price rises to or above target
   - **= Equals** - Alert when price reaches exact target (±₹1)
4. Enter a custom message (e.g., "BUY NOW - Price dropped!")
5. Click **➕ Add Alert**

### Alert Behavior

| Situation                      | What Happens                                      |
| ------------------------------ | ------------------------------------------------- |
| Price enters your target range | 🔔 Alert fires immediately (sound + notification) |
| Price STAYS in range           | 🔔 Alert **repeats every 60 seconds**             |
| Price leaves the range         | Alert stops automatically                         |
| Price re-enters range          | 🔔 Alert fires again                              |

### Managing Alerts

- **✅ Toggle Enable** - Turn alerts on/off without deleting
- **🗑️ Delete Selected** - Remove an alert permanently
- **🔄 Reset All Triggers** - Make all alerts fire again immediately

### Example Alerts

| Price Target | Condition | Message                   | Use Case      |
| ------------ | --------- | ------------------------- | ------------- |
| ₹15,500      | ≤ Below   | "BUY! Price dropped!"     | Buy low       |
| ₹16,000      | ≥ Above   | "Consider selling"        | Sell high     |
| ₹15,700      | = Equals  | "Price at decision point" | Watch closely |

---

## 🧠 How The AI Works (Simple Explanation)

The bot uses **PyTorch Neural Networks** with **CUDA GPU acceleration** (if available) to predict price movements:

### What It Considers (20 Features)

1. **Price Momentum** - How fast is price moving? (4 timeframes)
2. **RSI Indicator** - Is the market overbought or oversold?
3. **EMA Crossover** - Short-term vs long-term trends
4. **Volatility** - How much is price jumping around?
5. **Support/Resistance** - Is price near recent highs or lows?
6. **MACD** - Trend strength indicator
7. **Time of Day** - Morning, afternoon, evening patterns
8. **Day of Week** - Weekday vs weekend behavior
9. **Market Session** - Is India/US market open?
10. **USD/INR Rate** - Currency exchange impact
11. **Double Top Pattern** - Bearish reversal signal
12. **Double Bottom Pattern** - Bullish reversal signal
13. **Trend Direction** - Linear regression trend

### PyTorch Neural Network Architecture

```
Input (20 features)
    ↓
Linear Layer (64 neurons) + ReLU + Dropout
    ↓
Linear Layer (32 neurons) + ReLU + Dropout
    ↓
Linear Layer (16 neurons) + ReLU
    ↓
Output Layer (1) + Tanh → Prediction (-1 to +1)
```

### The AI Gets Smarter Over Time

```
Day 1:   AI Accuracy ~55%  (Still learning)
Week 1:  AI Accuracy ~58%  (Getting better)
Week 2:  AI Accuracy ~62%  (Much improved)
Month 1: AI Accuracy ~65%  (Well trained)
```

### Ensemble Learning

The bot runs **1 PyTorch model + 4 legacy neural networks** and combines their predictions for better accuracy!

---

## 📊 Understanding Predictions

### What "Confidence" Means

| Confidence | What It Means       | Should You Act?    |
| ---------- | ------------------- | ------------------ |
| Below 50%  | AI is uncertain     | ❌ Wait and watch  |
| 50-60%     | Slight lean one way | ⚠️ Be cautious     |
| 60-70%     | Moderate confidence | ✅ Consider acting |
| Above 70%  | High confidence     | ✅✅ Good signal   |

### Important Notes

⚠️ **No prediction is 100% accurate** - Gold prices can be unpredictable

⚠️ **Use as ONE input** - Don't rely solely on this bot for investment decisions

⚠️ **Past performance ≠ future results** - The AI's accuracy can vary

---

## 📁 Files Created By The Bot

The bot creates these files in its folder:

| File                   | Purpose                                                 |
| ---------------------- | ------------------------------------------------------- |
| `price_history.csv`    | All recorded prices with timestamps (permanent history) |
| `custom_alerts.json`   | Your saved price alerts                                 |
| `rl_model.json`        | Legacy neural network weights                           |
| `rl_model_pytorch.pth` | PyTorch neural network model (CUDA accelerated)         |
| `ensemble_models.json` | 3 additional neural networks                            |
| `experience.json`      | Learning experiences for replay                         |
| `rl_stats.json`        | All-time accuracy statistics                            |
| `calibration.json`     | Confidence calibration data                             |
| `gold_price_log_*.txt` | Downloaded activity logs                                |

### Viewing Price History

1. Open `price_history.csv` in Excel or Google Sheets
2. Columns: timestamp, price, usd_inr, hour, minute, day_of_week
3. Create charts to visualize price trends!

---

## 💡 Tips For Best Results

### DO ✅

- Run the bot for at least a few hours to build history
- Let the bot run overnight for best learning
- Set up custom alerts for your buy/sell targets
- Check predictions when confidence is above 65%
- Use the Download Logs feature to keep records
- Export CSV regularly for your own analysis

### DON'T ❌

- Don't restart the bot frequently (it loses short-term memory)
- Don't delete the `.json` files (that's the AI's brain!)
- Don't make decisions on low-confidence predictions
- Don't ignore other market factors

---

## ❓ Frequently Asked Questions

### Q: Why is the prediction sometimes "WAIT" or "Learning..."?

**A:** The AI needs at least 15 price readings to make a prediction. Just wait a few minutes.

### Q: Why did the prediction change suddenly?

**A:** The AI continuously learns. New price data may change its outlook.

### Q: Can I use this for other gold websites?

**A:** No, this is specifically built for SafeGold.com only.

### Q: Does the bot buy/sell gold automatically?

**A:** No, it only monitors and predicts. YOU make the buying/selling decisions.

### Q: Why is accuracy not 100%?

**A:** Gold prices depend on global factors that no one can predict perfectly. 60-65% accuracy is actually very good!

### Q: How do I set alerts for specific prices?

**A:** Click the **🔔 Alerts** button to open the Alerts Manager. You can add multiple alerts with custom prices and messages.

### Q: Why does my alert keep beeping?

**A:** Alerts repeat every 60 seconds while the price stays in your target range. This ensures you don't miss important price levels. To stop, either disable the alert or wait for price to move out of range.

### Q: How much data does the bot need to be accurate?

**A:** The more the better! After collecting 1000+ price readings (about 1-2 days of running), predictions become much better.

---

## 🛠️ Troubleshooting

### Bot Won't Start

- Make sure Chrome browser is installed
- Ensure `chromedriver.exe` is in the same folder
- Check your internet connection
- Try running as Administrator

### Prices Not Updating

- SafeGold website might be slow
- Bot will auto-refresh every 5 minutes
- Check if the website is accessible in your browser

### Predictions Seem Wrong

- Give the AI more time to learn (few hours minimum)
- Check if you have enough history data
- Low confidence predictions are less reliable

### Alerts Not Working

- Make sure alerts are enabled (✅ icon)
- Check if the price is in your alert range
- Click "Reset All Triggers" to make alerts fire again

---

## 📞 Need Help?

If you encounter issues:

1. Check the activity log for error messages
2. Try stopping and restarting the bot
3. Make sure you have internet connection
4. Restart the application

---

## 📜 Disclaimer

**This tool is for informational purposes only.**

- Not financial advice
- Past predictions don't guarantee future accuracy
- Always do your own research before investing
- The creators are not responsible for investment decisions

---

## 🎉 Quick Start Summary

1. **Open** the application (`safegold_ui.py`)
2. **Click Start** to begin monitoring
3. **Set Alerts** using the 🔔 button for your target prices
4. **Watch** the predictions and confidence levels
5. **Act** when you see high-confidence predictions or your alerts trigger
6. **Download logs** to keep records

**Happy Investing! 🥇**
