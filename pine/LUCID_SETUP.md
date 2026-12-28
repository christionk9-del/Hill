# LucidFlex automation: setup guide

TradingView runs the strategy and sends alerts. TradersPost turns each alert into an order on your
Lucid account through Tradovate. It runs in the cloud, so your computer can be off.

## What you need
- LucidFlex 50K issued with **Tradovate** login details (not Rithmic). Ask before you buy.
- Written confirmation from Lucid support that automated orders through TradersPost are fine on LucidFlex.
- TradingView Essential or higher, with two-factor login turned on (webhooks need both).
- TradingView's real-time CME data. Delayed data makes every trade late.
- A TradersPost plan that includes futures.

## Step 1: Load the script (practice, no orders)
1. In TradingView open **MNQ1!** on a **5-minute** chart.
2. Open Pine Editor, paste all of `lucid_mnq_bridge.pine`, Save, then Add to chart.
   If TradingView shows an error, copy the message and send it to Claude.
3. In the script's settings check: 2 contracts, daily limit 1000, target 3100, and best day 40
   (50 if you bought the add-on). Set "Count profit from" to your first trading day.
4. The box at the top right should say **PRACTICE: 2 MNQ**.
5. In the Strategy Tester, check that entries fall between 9:35 and 1:30 New York and nothing is held past 4:00.

## Step 2: Connect TradersPost to a paper account
1. Connect TradersPost's **paper** account first, not Lucid.
2. Create a futures strategy and copy its webhook URL. Keep it private: anyone with it can send you trades.
3. Subscribe the paper account with these settings:
   - Allow signal override (use the quantity in the alert): **on**
   - Cancel existing open orders before placing new orders: **on**
   - Allow add to position: **off**
   - Submit orders automatically: **on**
4. In the script settings tick **Send orders to the bridge**. The box now says SENDING ORDERS.
5. Create ONE alert on the strategy:
   - Condition: this strategy, **Order fills and alert() function calls**
   - Message: `{{strategy.order.alert_message}}`
   - Webhook URL: the TradersPost address
   - Expiration: the longest allowed

## Step 3: Check it on paper for at least two weeks
- Every entry shows 2 MNQ **and** a working stop order.
- After every exit you are flat with **no stop order left working**. A leftover stop can open a new trade.
- An extra "exit" arrives at 4:05 PM each day. TradersPost ignoring it when you are flat is normal.
- Compare fills with the chart and note the difference.

## Step 4: Switch to Lucid
Connect the Tradovate login, subscribe the Lucid account with the same settings, and turn off the paper one.
Watch the first few trades. After you pass, set the target to 0 and update the TradersPost account.

## Keep in mind
- **Changed a setting? Delete the alert and make a new one.** An alert keeps the settings it was created with.
- Alerts expire (reportedly after 2 months on Essential). Set a reminder to renew.
- The broker holds only the first stop. The tighter trailing stop lives in TradingView, so if TradingView
  or TradersPost goes down mid-trade, you still have the first stop but not the trailing one or the 4:00 PM exit.
  Lucid reportedly closes positions at 4:45 PM, but do not rely on that.
- The daily limit and target use the chart's P&L, not your account's. A price jump can go past the limit:
  it happened on 1 of 476 backtest days (-$1,601 against a $1,000 limit).
- To stop: pause the alert in TradingView, then flatten in Tradovate.
- Holidays are built in through 2027.
