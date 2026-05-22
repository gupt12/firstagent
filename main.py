import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import yfinance as yf
from crewai import Agent, Task, Crew, Process
from langchain_community.tools.tavily_search import TavilyQueryResult

# 1. FETCH LIVE MARKET DATA
def get_market_data():
    assets = {
        "Nifty 50": "^NSEI",
        "Gold Futures": "GC=F",
        "Silver Futures": "SI=F"
    }
    summary = ""
    for name, ticker in assets.items():
        try:
            data = yf.Ticker(ticker)
            hist = data.history(period="2d")
            if len(hist) >= 2:
                close_today = hist['Close'].iloc[-1]
                close_prev = hist['Close'].iloc[-2]
                pct_change = ((close_today - close_prev) / close_prev) * 100
                summary += f"• {name}: Current Close: {close_today:.2f} ({pct_change:+.2f}%)\n"
            else:
                summary += f"• {name}: Data temporarily unavailable\n"
        except Exception as e:
            summary += f"• {name}: Error fetching data: {str(e)}\n"
    return summary

# 2. EMAIL DELIVERY SYSTEM
def send_email_report(content):
    sender = os.environ.get("SENDER_EMAIL")
    password = os.environ.get("SENDER_PASSWORD")
    receiver = os.environ.get("EMAIL_RECEIVER")
    
    if not all([sender, password, receiver]):
        print("Skipping email: Credentials not set in environment.")
        return

    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = receiver
    msg['Subject'] = "📊 Your Daily 9:00 AM Gold, Silver & Nifty Strategy Brief"
    
    msg.attach(MIMEText(content, 'html'))
    
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.connect('smtp.gmail.com', 587)
        server.login(sender, password)
        server.sendmail(sender, receiver, msg.as_string())
        server.quit()
        print("Daily report successfully delivered to email.")
    except Exception as e:
        print(f"Failed to send email: {e}")

# 3. AI MULTI-AGENT EXECUTION
def main():
    market_stats = get_market_data()
    search_tool = TavilyQueryResult()

    # Define specialized agents
    researcher = Agent(
        role="Senior Financial News Scraper",
        goal="Gather top global macroeconomic news affecting Indian markets, Gold, and Silver today.",
        backstory="An expert financial data scraper tracking global economic indicators, commodity updates, and NSE news.",
        tools=[search_tool],
        verbose=True,
        memory=False
    )

    strategist = Agent(
        role="Chief Investment Strategist",
        goal="Provide clear, concise trading recommendations for Nifty 50, Gold, and Silver.",
        backstory="A seasoned market strategist known for translating complex global sentiment and technical indicators into explicit entry, target, and stop-loss levels.",
        verbose=True,
        memory=False
    )

    # Define sequential tasks
    research_task = Task(
        description=f"Analyze current news sentiment surrounding Gold, Silver, and Nifty 50. Use search tools to identify major breaking developments overnight. Current price status:\n{market_stats}",
        expected_output="A consolidated technical and fundamental data summary of market-moving triggers.",
        agent=researcher
    )

    strategy_task = Task(
        description="Using the raw intelligence gathered, construct an executive daily trading strategy brief. For Nifty 50, Gold, and Silver, explicitly outline: 1. Core market sentiment 2. Immediate support/resistance triggers 3. Clear action strategies (Buy/Sell/Hold). Format the output cleanly in HTML with markdown components for readability.",
        expected_output="An institutional-grade HTML financial daily advice brief.",
        agent=strategist
    )

    # Put the crew together
    financial_crew = Crew(
        agents=[researcher, strategist],
        tasks=[research_task, strategy_task],
        process=Process.sequential
    )

    result = financial_crew.kickoff()
    
    # Send report out
    send_email_report(str(result))

if __name__ == "__main__":
    main()