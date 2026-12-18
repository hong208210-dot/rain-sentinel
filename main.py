import asyncio, json, logging, os, time, uuid
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import websockets

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
LOG = logging.getLogger('rain')
MARKET = os.getenv('MARKET', 'KRW-BTC')
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
CHAT_ID = os.getenv('TELEGRAM_CHAT_ID', '')
INITIAL_CASH = 100000.0
ORDER_KRW = 20000.0
FEE_RATE = 0.0005  # illustrative, adjust for actual fees
SLIPPAGE = 0.001  # illustrative, each side
STOP_PCT = 0.02
TAKE_PCT = 0.035
COOLDOWN_SECONDS = 1800
MAX_ENTRIES_DAY = 3
MAX_DAILY_LOSS = 3000.0


def notify(message):
    LOG.info(message.replace('\n', ' | '))
    if not TOKEN or not CHAT_ID:
        return
    try:
        body = urlencode({'chat_id': CHAT_ID, 'text': message}).encode()
        req = Request(f'https://api.telegram.org/bot{TOKEN}/sendMessage', data=body)
        with urlopen(req, timeout=10) as res:
            res.read()
    except Exception as exc:
        LOG.warning('Telegram notification failed: %s', exc)


class Simulator:
    def __init__(self):
        self.cash = INITIAL_CASH
        self.qty = 0.0
        self.entry_price = 0.0
        self.entry_cost = 0.0
        self.day = datetime.now(timezone.utc).date()
        self.day_start_equity = INITIAL_CASH
        self.entries_today = 0
        self.last_entry = 0.0
        self.trades = deque()
        self.last_price = None
        self.last_heartbeat = 0

    def equity(self, price):
        return self.cash + self.qty * price * (1 - FEE_RATE - SLIPPAGE)

    def on_trade(self, d):
        if d.get('type') != 'trade' or d.get('code') != MARKET:
            return
        price = float(d['trade_price'])
        volume = float(d['trade_volume'])
        side = d.get('ask_bid')
        ts = float(d.get('trade_timestamp', int(time.time()*1000))) / 1000
        now = time.time()
        self.last_price = price
        self.trades.append((ts, price, volume, side))
        while self.trades and self.trades[0][0] < ts - 300:
            self.trades.popleft()
        today = datetime.now(timezone.utc).date()
        if today != self.day:
            self.day = today
            self.day_start_equity = self.equity(price)
            self.entries_today = 0
        if self.qty > 0:
            if price <= self.entry_price * (1 - STOP_PCT):
                self.sell(price, '손절 조건')
            elif price >= self.entry_price * (1 + TAKE_PCT):
                self.sell(price, '목표 수익 조건')
        if now - self.last_heartbeat > 3600:
            self.last_heartbeat = now
            notify(f'RAIN 정상 작동 | {MARKET} {price:,.0f}원 | 가상 총자산 {self.equity(price):,.0f}원')
        if self.qty or len(self.trades) < 30 or now - self.last_entry < COOLDOWN_SECONDS:
            return
        if self.entries_today >= MAX_ENTRIES_DAY or self.equity(price) <= self.day_start_equity - MAX_DAILY_LOSS:
            return
        recent = [x for x in self.trades if x[0] >= ts - 60]
        if len(recent) < 15 or self.trades[-1][0] - self.trades[0][0] < 240:
            return
        buy = sum(p*v for _,p,v,s in recent if s == 'BID')
        sell = sum(p*v for _,p,v,s in recent if s == 'ASK')
        low = min(x[1] for x in self.trades)
        high = max(x[1] for x in self.trades)
        # Illustrative, not validated: at least 0.35% 5m range,
        # recovered >=0.25% from low, not chasing upper extreme.
        if sell > 0 and buy/sell >= 1.3 and high/low >= 1.0035 and price/low >= 1.0025 and price <= high * 0.999:
            self.buy(price, buy/sell)

    def buy(self, price, ratio):
        cost = min(ORDER_KRW, self.cash)
        if cost < ORDER_KRW:
            return
        fill = price * (1 + SLIPPAGE)
        qty = cost * (1 - FEE_RATE) / fill
        self.cash -= cost
        self.qty = qty
        self.entry_price = fill
        self.entry_cost = cost
        self.last_entry = time.time()
        self.entries_today += 1
        notify(f'🧪 가상 매수 | {MARKET}\n기준가 {price:,.0f}원 / 가상체결가 {fill:,.0f}원\n가상 사용금액 {cost:,.0f}원\n최근 60초 매수/매도 체결대금 비율 {ratio:.2f}\n※ 실거래 아님')

    def sell(self, price, reason):
        fill = price * (1 - SLIPPAGE)
        proceeds = self.qty * fill * (1 - FEE_RATE)
        pnl = proceeds - self.entry_cost
        self.cash += proceeds
        self.qty = 0.0
        self.entry_price = 0.0
        self.entry_cost = 0.0
        notify(f'🧪 가상 매도 | {reason}\n가상체결가 {fill:,.0f}원\n손익 {pnl:+,.0f}원\n잔여 가상 현금 {self.cash:,.0f}원\n※ 실거래 아님')


async def run():
    sim = Simulator()
    notify(f'RAIN Sentinel v0.1 시작 | {MARKET}\n가상자금 100,000원 / 1회 20,000원\n실제 주문 기능 없음')
    delay = 2
    while True:
        try:
            async with websockets.connect('wss://api.upbit.com/websocket/v1', ping_interval=20, ping_timeout=20, max_size=2**20) as ws:
                await ws.send(json.dumps([
                    {'ticket': str(uuid.uuid4())},
                    {'type': 'trade', 'codes': [MARKET], 'is_only_realtime': True},
                    {'format': 'DEFAULT'}
                ]))
                LOG.info('WebSocket connected to %s', MARKET)
                delay = 2
                async for raw in ws:
                    try:
                        d = json.loads(raw)
                        sim.on_trade(d)
                    except (KeyError, ValueError, TypeError) as exc:
                        LOG.warning('Invalid trade message: %s', exc)
        except Exception as exc:
            LOG.warning('WebSocket disconnected: %s; retry in %ds', exc, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


if __name__ == '__main__':
    asyncio.run(run())
