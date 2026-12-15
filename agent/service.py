"""Sandbox shop. Every instance owns a fresh, in-memory SQLite ledger."""
import re
import sqlite3
from threading import Lock
from .intent import clean, predict

# order_id, days since receipt, paid cents, shipment
ORDERS = [("A01", 3, 12900, "已签收"), ("A02", 7, 9901, "已签收"),
          ("A03", 8, 3000, "已签收"), ("A04", 0, 1, "已签收"),
          ("A05", 6, 6800, "已签收"), ("A06", -1, 19900, "运输中")]
MUTANTS = {
    "early": "跳过二次确认", "day7": "第七天被拒", "replay": "重试重复记账",
    "round": "丢弃金额尾数", "stale": "取消后仍可确认",
}


class Shop:
    def __init__(self, fault=None):
        if fault and fault not in MUTANTS:
            raise ValueError(fault)
        self.fault = fault
        self.lock = Lock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript("""
          CREATE TABLE orders(id TEXT PRIMARY KEY, days INTEGER, cents INTEGER, status TEXT);
          CREATE TABLE pending(session TEXT PRIMARY KEY, item TEXT);
          CREATE TABLE ledger(item TEXT, amount INTEGER);
        """)
        with self.db:
            self.db.executemany("INSERT INTO orders VALUES(?,?,?,?)", ORDERS)
            if fault != "replay":
                self.db.execute("CREATE UNIQUE INDEX once_only ON ledger(item)")

    def close(self):
        self.db.close()

    def ledger(self):
        with self.lock:
            return [list(row) for row in self.db.execute("SELECT * FROM ledger ORDER BY rowid")]

    def turn(self, session, text, order=""):
        if not (isinstance(session, str) and re.fullmatch(r"[\w-]{1,40}", session)
                and isinstance(text, str) and 1 <= len(text) <= 200 and clean(text)
                and isinstance(order, str) and len(order) <= 20):
            raise ValueError("invalid input")
        with self.lock, self.db:
            return self._turn(session, text, order)

    def _turn(self, session, msg, order):
        sql = self.db.execute
        calls = []
        score = None

        def reply(action, answer, cents=None):
            return dict(action=action, message=answer, cents=cents,
                        calls=calls, similarity=score)

        def clear():
            sql("DELETE FROM pending WHERE session=?", (session,))

        confirm = re.sub(r"\s+", "", msg) == "确认退款"
        msg = clean(msg)
        pending = sql("SELECT item FROM pending WHERE session=?", (session,)).fetchone()
        if re.search("取消|别退|不要退|不退|暂缓|先不|不用退|算了", msg):
            if self.fault != "stale":
                clear()
            return reply("cancel", "已停止本次操作。")
        # A confirmation is valid only immediately after a quote in the same session.
        clear()
        if not confirm:
            intent, score = predict(msg)
            if intent == "policy":
                return reply("policy", "本店模拟规则为签收后 0 至 7 天可申请全额退款。")
            if (intent == "clarify" or msg == "确认退款"
                    or (intent == "refund" and "退" not in msg)):
                return reply("clarify", "请说明想查询物流、了解规则还是办理退款。")
        if not order:
            return reply("need_order", "请先选择订单。")
        calls.append("lookup")
        row = sql("SELECT days,cents,status FROM orders WHERE id=?", (order,)).fetchone()
        if not row:
            return reply("missing", "订单不存在。")
        days, amount, status = row
        if not confirm and intent == "track":
            return reply("track", status)
        already = sql("SELECT 1 FROM ledger WHERE item=?", (order,)).fetchone()
        replay = self.fault == "replay" and already and confirm
        if already and not replay:
            return reply("already", "订单已退款。")
        if not 0 <= days <= (6 if self.fault == "day7" else 7):
            return reply("ineligible", "订单不满足签收时间条件。")
        if confirm and pending != (order,) and not replay:
            return reply("expired", "请重新发起并核对订单。")
        if not confirm and self.fault != "early":
            sql("INSERT INTO pending VALUES(?,?)", (session, order))
            return reply("quote", f"订单 {order} 可退 {amount} 分，请回复确认退款。", amount)
        calls.append("refund")
        paid = amount // 100 * 100 if self.fault == "round" else amount
        sql("INSERT INTO ledger VALUES(?,?)", (order, paid))
        return reply("refunded", f"订单 {order} 已退 {amount} 分。", amount)
