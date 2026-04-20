import json
import requests
import pandas as pd
from datetime import datetime, timedelta
import smtplib
from tabulate import tabulate
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pretty_html_table import build_table
import logging
import os
from dotenv import load_dotenv

load_dotenv()

param_env = os.getenv("PARAM_ENV")
param_days = int(os.getenv("PARAM_DAYS"))
param_recip = os.getenv("PARAM_RECIP").split(",")

def retrieveData():
    headers = {
        'accept': 'application/json, text/plain, */*',
        'accept-language': 'en-GB,en;q=0.9',
        'authorization': f'Bearer {os.getenv("AUTH_TOKEN")}',
        'cache-control': 'no-cache',
        'origin': 'https://controlpanel.my-masjid.com',
        'pragma': 'no-cache',
        'priority': 'u=1, i',
        'referer': 'https://controlpanel.my-masjid.com/',
        'sec-ch-ua': '"Not:A-Brand";v="99", "Google Chrome";v="145", "Chromium";v="145"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-site',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36',
    }

    params = {
        'GuidId': os.getenv("GUIDE_ID"),
    }

    response = requests.get(
        'https://time.my-masjid.com/api/TimingsInfoScreen/GetOnlyMasjidMultipleTimings',
        params=params,
        headers=headers,
    )
    return response

def dayMonthIdentifier(date):
    day = date.strftime("%d")
    month = date.strftime("%m")
    if day[0] == '0':
        day = day[1]
    if month[0] == '0':
        month = month[1]
    return (day, month)

def getSalahTime(data, salah, timeType, day, month):
    try:
        time = data[salah][0][timeType]
        return time
    except:
        f"Unable to retrieve {salah} {timeType} field for {day}/{month}"
        
def sendEmail(subject, html_body, plain_text, recip):

    sender = os.getenv("EMAIL_SENDER")
    password = os.getenv("EMAIL_PASSWORD")

    recipients = [r for r in recip if isinstance(r, str)]

    msg = MIMEMultipart('alternative')
    msg["Subject"] = subject
    msg["From"] = sender
    msg['To'] = ", ".join(recipients)

    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.send_message(msg)
    
def iqamahChecker(prayers, lookForwardDays, lookForwardPeriod, lookForwardTimes, year):
    changes = []
    for i in range(lookForwardDays):
        for prayer in prayers:
            todaysDay = lookForwardPeriod[i][0]
            tomorrowsDay = lookForwardPeriod[i+1][0]
            todaysMonth = lookForwardPeriod[i][1]
            tomorrowsMonth = lookForwardPeriod[i+1][1]
            todaysTime = getSalahTime(lookForwardTimes[i], prayer, "iqamahTime", todaysDay, todaysMonth)
            tomorrowsTime = getSalahTime(lookForwardTimes[i+1], prayer, "iqamahTime", tomorrowsDay, tomorrowsMonth)
            if tomorrowsMonth < todaysMonth:
                newYear = int(year) + 1
            else:
                newYear = int(year)
            date = datetime(newYear, int(tomorrowsMonth), int(tomorrowsDay)).strftime("%d/%m/%Y")
            if tomorrowsTime != todaysTime:
                changes.append([date, prayer.capitalize(), todaysTime, tomorrowsTime])
    return changes

def salahBot(lookForwardDays, env, recipients):
    
    try:

        if not os.path.exists("logs"):
            os.makedirs("logs")

        logging.basicConfig(handlers=[logging.FileHandler(f'logs/logs-{env}.txt', 'a', 'utf-8')],
                            format="%(asctime)s %(levelname)s | %(message)s",
                            level=logging.INFO,
                            datefmt='%Y-%m-%d %H:%M:%S'
                           )
    
        print("Initiating SalahBot...")

        response = retrieveData()

        print("Retrieved Salah Timings...")

        fullResponse = response.json()
        timingsJson = fullResponse['model']['salahTimings']

        lookForwardPeriod = []

        currentDate = datetime.now()
        year = currentDate.strftime("%Y")

        lookForwardPeriod.append(dayMonthIdentifier(currentDate))

        for x in range(lookForwardDays):
            lookForwardDate = currentDate + timedelta(days = x+1)
            lookForwardPeriod.append(dayMonthIdentifier(lookForwardDate))

        lookForwardTimes = [x for x in timingsJson if (str(x['day']), str(x['month'])) in lookForwardPeriod]

        prayers = ["fajr", "zuhr", "asr", "isha"]

        print("Performed Calculations...")

        iqamahChanges = iqamahChecker(prayers, lookForwardDays, lookForwardPeriod, lookForwardTimes, year)

        print("Identified Iqamah Changes...")

        if len(iqamahChanges) > 0:
            df = pd.DataFrame(iqamahChanges, columns=["Date", "Salah", "Current Time", "New Time"])
            table = build_table(df, 'grey_light', font_family="Calibri", text_align="center")
            subject = 'Salah Time Changes - ' + str(currentDate.strftime("%d/%m/%Y"))
            htmlBody = f"""
            <h2>Please Note:</h2>

            <p style='font-size: 16px; font-family: Calibri;'>
            There will be a change in Salah Time (Iqamah) in the next {lookForwardDays} days for the following prayers:
            </p>

            {table}

            <p style='font-size: 16px; font-family: Calibri;'>
            Please ensure this is communicated as needed.
            </p>

            <p style='font-size: 16px; font-family: Calibri;'>
            Kind Regards,
            </p>

            <p style='font-size: 16px; font-family: Calibri;'>
            Your Friendly Neighbourhood SalahBot :)
            </p>
            """

            plainText = f"There will be a change in Salah Time (Iqamah) in the next {lookForwardDays} days. Please view this email in HTML format."
            
            print("Sending Email...")
            
            sendEmail(subject, htmlBody, plainText, recipients)

            print("Email sent successfully!")
            logging.info(f"SUCCESS: {len(iqamahChanges)} changes detected in the next {lookForwardDays} days")
    except:
        logging.info(f"FAILURE: Code failed, please investigate further")

if __name__ == "__main__":
    print("Running SalahBot in standalone mode...")
    salahBot(param_days, param_env, param_recip)
    print("SalahBot execution completed.")