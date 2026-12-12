import asyncio
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

URL = "https://www.gasbuddy.com/gasprices/british-columbia/richmond"
TIME_ZONE = ZoneInfo("America/Vancouver")

BRAND_KEYWORDS = [
    "Super Save",
    "Mobil",
    "Petro-Canada",
    "Chevron",
    "Shell",
    "Esso",
    "Domo",
    "Pioneer",
    "Petro",
    "Husky",
    "Costco",
    "Walmart",
    "Safeway",
    "Parkland",
    "Caltex",
    "Sinopec",
    "7-Eleven",
    "On the Run",
    "On The Run",
]


def is_valid_station_name(name):
    if not name or len(name) < 3 or len(name) > 50:
        return False
    if "¢" in name:
        return False
    if any(
        kw in name
        for kw in [
            "Find Gas",
            "Gas Tools",
            "Log In",
            "SIGN UP",
            "Amenities",
            "Reviews",
            "Details",
            "VIEW FULL",
            "Richmond",
            "BC",
        ]
    ):
        return False
    if name.replace(" ", "").isdigit():
        return False
    if name.startswith("Buddy_") or name.startswith("GS"):
        return False
    if name.lower() in ["home", "top 10", "show map", "regular fuel"]:
        return False
    if any(unit in name for unit in ["Minutes", "Hour", "Days", "Ago"]):
        return False
    return True


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True, args=["--disable-blink-features=AutomationControlled"]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
        )
        page = await context.new_page()
        page.set_default_timeout(60000)

        await page.goto(URL, wait_until="domcontentloaded")
        await asyncio.sleep(8)

        capture_time = datetime.now(TIME_ZONE).strftime("%Y-%m-%d %H:%M:%S")

        data = await page.evaluate("""() => {
            const divs = document.querySelectorAll('div[class*="station"], div[class*="card"], article, section[class*="list"]');
            const stations = [];
            const seenNames = new Set();
            
            divs.forEach((div) => {
                const text = div.innerText;
                const priceMatch = text.match(/(\d+\.?\d*)\s*¢/);
                
                if (priceMatch) {
                    const price = priceMatch[1];
                    const lines = text.split('\\n').map(l => l.trim()).filter(l => l);
                    
                    let name = '';
                    
                    for (let j = 0; j < Math.min(lines.length, 40); j++) {
                        const line = lines[j];
                        
                        if (line.includes('¢')) continue;
                        if (line.includes('Richmond') || line.includes(', BC')) continue;
                        
                        const skipPhrases = ['Amenities', 'Reviews', 'Details', 'VIEW FULL', 
                                           'Pay at Pump', 'Restrooms', 'Air Pump', 'ATM', 
                                           'C-Store', 'Propane', 'Car Wash', 'Lotto', 
                                           'Service Station', 'Full Service', 'Loyalty', 
                                           'Restaurant', 'Membership', 'Payphone', 
                                           'Minutes', 'Hour', 'Days', 'Ago'];
                        
                        if (skipPhrases.some(p => line.includes(p))) continue;
                        if (/^\\d{3,}$/.test(line)) continue;
                        
                        for (const brand of ['Super Save', 'Mobil', 'Petro-Canada', 'Chevron', 
                                           'Shell', 'Esso', 'Domo', 'Pioneer', 'Petro', 'Husky', 
                                           'Costco', 'Walmart', 'Safeway', 'Parkland']) {
                            if (line.includes(brand)) {
                                name = line;
                                break;
                            }
                        }
                        
                        if (name) break;
                    }
                    
                    if (name && !seenNames.has(name)) {
                        seenNames.add(name);
                        stations.push({ name, price });
                    }
                }
            });
            
            return stations.slice(0, 10);
        }""")

        print(f"Capture Time: {capture_time}")
        print(f"Number of stations found: {len(data)}")
        print()

        print("Station Name,Price ($/L),Capture Time")
        for station in data:
            price_cents = float(station["price"])
            price_liters = price_cents / 100
            print(f"{station['name']},{price_liters:.3f},{capture_time}")

        if data:
            prices = [float(s["price"]) / 100 for s in data]
            avg_price = sum(prices) / len(prices)
            print(f"\nAverage Price: ${avg_price:.3f}/L")

        with open("gas_prices.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Station", "Price ($/L)", "Capture Time"])
            for station in data:
                price_liters = float(station["price"]) / 100
                writer.writerow([station["name"], f"{price_liters:.3f}", capture_time])
            if data:
                prices = [float(s["price"]) / 100 for s in data]
                avg_price = sum(prices) / len(prices)
                writer.writerow([])
                writer.writerow(["Average Price", f"${avg_price:.3f}/L", ""])

        print("\nCSV file saved to: gas_prices.csv")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
