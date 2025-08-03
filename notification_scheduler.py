import logging
import schedule, requests, time
import botsettings as config
from db import get_collection
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
logger = logging.getLogger(__name__)
logger.setLevel(config.LOG_LEVEL)
TELEGRAM_BOT_TOKEN = config.TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID = config.TELEGRAM_CHAT_ID

TRIANGULAR_SCANNER_COLLECTION = get_collection(config.TRIANGULAR_SCANNER_COLLECTION)
CROSS_EXCHANGE_SCANNER_COLLECTION = get_collection(config.CROSS_EXCHANGE_SCANNER_COLLECTION)

EMAIL_SENDER = config.EMAIL_SENDER
EMAIL_APP_PASSWORD = config.EMAIL_APP_PASSWORD
EMAIL_RECEIVER = config.EMAIL_RECEIVER
EMAIL_SUBJECT = config.EMAIL_SUBJECT

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = EMAIL_SENDER
SMTP_PASSWORD = EMAIL_APP_PASSWORD
TO_EMAIL = EMAIL_RECEIVER
FROM_EMAIL = SMTP_USER
subject = EMAIL_SUBJECT


def get_today_highest_profit_opportunity(collection, today_start):
    query = {
        "status": True,
        "timestamp": {"$gte": today_start}
    }

    cursor = collection.find(query).sort("profit", -1).limit(1)

    try:
        return next(cursor)
    except StopIteration:
        return None  # No valid data found


def message_body():
    total_cycles_completed = 0
    executed_opportunity_count = 0
    wallet_total = 0
    profit_last_hour = 0
    profit_today = 0
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    trade_amount = 0.3
    buy_fee = 0.001
    sell_fee = 0.001
    withdraw_base_fee = 0.0005
    withdraw_quote_fee = 4.5

    # Triangular top opportunity (dummy data)
    base_price = 0
    mid_price = 0.06010
    quote_price = 0
    base_fee = 0.1
    mid_fee = 0.1
    quote_fee = 0.1
    withdraw_fee = 1.2
    base_amount = 1.0
    top_cross_exchange_opportunity = get_today_highest_profit_opportunity(CROSS_EXCHANGE_SCANNER_COLLECTION, today_start)
    top_triangular_exchange_opportunity = get_today_highest_profit_opportunity(TRIANGULAR_SCANNER_COLLECTION, today_start)
    net_profit = top_cross_exchange_opportunity['Buy'] - top_cross_exchange_opportunity['Sell']
    adjusted_triangular_count, raw_triangular_count,adjusted_cross_count, raw_cross_count ,total_adjusted_count, total_raw_count = get_opportunity_counts(TRIANGULAR_SCANNER_COLLECTION, CROSS_EXCHANGE_SCANNER_COLLECTION, today_start)
    message_body = (
        "Hello!\n\n"
        "Here’s your hourly report:\n\n"
        f"Raw Triangular Arbitrage Opportunities Identified:  {raw_triangular_count}\n"
        f"Adjusted Triangular Arbitrage Opportunities Identified:  {adjusted_triangular_count}\n"
        f"Raw Cross-Exchange Arbitrage Opportunities Identified:  {raw_cross_count}\n"
        f"Adjusted Cross-Exchange Arbitrage Opportunities Identified:  {adjusted_cross_count}\n"
        f"Total Raw Opportunities Identified:  {total_raw_count}\n\n"
        f"Total Adjusted Opportunities Identified:  {total_adjusted_count}\n\n"
        f"Opportunities Executed:  {executed_opportunity_count}\n"
        f"Cycles Completed:  {total_cycles_completed}\n\n"
        f"Wallet Total:  {wallet_total:.2f} USDT\n"
        f"1hr Profit:  {profit_last_hour:.2f} USDT\n"
        f"Profit Today:  {profit_today:.2f} USDT\n\n"
        "Top Opportunities Overview\n"
        
        "Top Cross-Exchange Arbitrage Opportunity\n"
        f"    • Pair: {top_cross_exchange_opportunity['symbol']}\n"
        f"    • Buy from: {top_cross_exchange_opportunity['exchange1']} @ ${top_cross_exchange_opportunity['Buy']:.2f} (adjusted for volume)\n"
        f"    • Sell to: {top_cross_exchange_opportunity['exchange2']} @ ${top_cross_exchange_opportunity['Sell']:.2f} (adjusted for volume)\n"
        f"    • Trade amount: {trade_amount} BTC\n"
        f"    • Buy taker fee: {buy_fee:.3f}%\n"
        f"    • Sell taker fee: {sell_fee:.3f}%\n"
        f"    • Withdraw fee (base): {withdraw_base_fee:.4f} BTC\n"
        f"    • Withdraw fee (quote): {withdraw_quote_fee:.1f} USDT\n"
        f"    • Total cost: ${top_cross_exchange_opportunity['Buy']:.6f}\n"
        f"    • Total return: ${top_cross_exchange_opportunity['Sell']:.6f}\n"
        f"    • Net profit: ${net_profit:.6f} ({top_cross_exchange_opportunity['profit']:.4f}%)\n\n"

        "Top Triangular Arbitrage Opportunity\n"
        f"    • Exchange: {top_triangular_exchange_opportunity['exchange']}\n"
        f"    • Triangle: {top_triangular_exchange_opportunity['cycle']}\n"
        f"    • Buy Base with taker ({base_fee:.3f}%): {base_price:.2f} (adjusted)\n"
        f"    • Buy Mid with taker ({mid_fee:.3f}%): {mid_price:.5f} (adjusted)\n"
        f"    • Buy Quote with taker ({quote_fee:.3f}%): {quote_price:.2f} (adjusted)\n"
        f"    • Withdraw fee: {withdraw_fee} USD\n"
        f"    • Base amount: {base_amount}\n"
        f"    • Final amount: {top_triangular_exchange_opportunity['profit']:.6f}\n"
        f"    • Return amount: {top_triangular_exchange_opportunity['profit']:.6f}\n"
        f"    • Profit Percentage: {top_triangular_exchange_opportunity['profit']:.4f}%\n\n"

        "Regards,\n"
        "Arbitrage Bot 🤖"
    )

    return message_body


def get_opportunity_counts(triangular_collection, cross_exchange_collection, today_start):
    logger.info(f"Counting opportunities since {today_start.isoformat()}")

    adjusted_triangular_count = triangular_collection.count_documents({
        "status": True,
        "timestamp": {"$gte": today_start}
    })
    raw_triangular_count = triangular_collection.count_documents({
        "status": False,
        "timestamp": {"$gte": today_start}
    })

    logger.info(f"Found {adjusted_triangular_count} triangular opportunities today")

    adjusted_cross_count = cross_exchange_collection.count_documents({
        "status": True,
        "timestamp": {"$gte": today_start}
    })
    raw_cross_count = cross_exchange_collection.count_documents({
        "status": False,
        "timestamp": {"$gte": today_start}
    })

    logger.info(f"Found {adjusted_cross_count} cross-exchange opportunities today")

    total_adjusted_count = adjusted_triangular_count + adjusted_cross_count
    total_raw_count = raw_triangular_count + raw_cross_count

    return (
        adjusted_triangular_count,
        raw_triangular_count,
        adjusted_cross_count,
        raw_cross_count,
        total_adjusted_count,
        total_raw_count
    )



def send_telegram_message(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message
    }
    try:
        response = requests.post(url, json=payload)
        print("✅ Telegram response:", response.json())
    except Exception as e:
        print("Failed to send Telegram message:", str(e))


def send_email(subject, body, to_email, from_email, smtp_server, smtp_port, smtp_user, smtp_password):
    try:
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = subject

        msg.attach(MIMEText(body, 'plain'))

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

        print("✅ Email sent successfully!")

    except Exception as e:
        print(f"❌ Failed to send email: {e}")


def job():
    print("📤 Running hourly notification job")
    message = message_body()
    send_telegram_message(message)

    send_email(
            subject=subject,
            body=message,
            to_email=TO_EMAIL,
            from_email=FROM_EMAIL,
            smtp_server=SMTP_SERVER,
            smtp_port=SMTP_PORT,
            smtp_user=SMTP_USER,
            smtp_password=SMTP_PASSWORD
        )

# schedule.every().hour.do(job)
schedule.every(1).minutes.do(job)

while True:
    schedule.run_pending()
    time.sleep(1)
