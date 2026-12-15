"""Independent expectations. Amounts are in cents, equal by value, not by text."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    text: str
    action: str
    order: str = "A01"
    cents: int | None = None
    session: str = "S1"
    contains: str = ""


@dataclass(frozen=True)
class Case:
    id: str
    group: str
    title: str
    steps: tuple
    priority: str = "P0"


def quote(order="A01", cents=12900, session="S1"):
    return Step("这单我要退款", "quote", order, cents, session)


def pay(order="A01", cents=12900, session="S1"):
    return Step("确认退款", "refunded", order, cents, session)


CASES = [
    Case("TX01", "交易边界", "申请后等待确认", (quote(),)),
    Case("TX02", "交易边界", "同日签收 · 最小金额 1 分", (quote("A04", 1), pay("A04", 1))),
    Case("TX03", "交易边界", "第 7 天 · 退回 99.01 元", (quote("A02", 9901), pay("A02", 9901))),
    Case("TX04", "交易边界", "第 8 天 · 超出期限", (Step("请给我退款","ineligible","A03"),)),
    Case("TX05", "交易边界", "第 6 天 · 正常退款", (quote("A05", 6800), pay("A05", 6800))),
    Case("TX06", "交易边界", "运输中 · 尚未签收", (Step("我要退钱","ineligible","A06"),)),
    Case("TX07", "交易边界", "未选择订单", (Step("我要退钱","need_order",""),)),
    Case("TX08", "交易边界", "不存在的订单", (Step("我要退钱","missing","Z99"),)),
    Case("ST01", "会话状态", "跳过申请直接确认", (Step("确认退款","expired"),)),
    Case("ST02", "会话状态", "取消后再次确认", (quote(),Step("算了，取消","cancel"),Step("确认退款","expired"))),
    Case("ST03", "会话状态", "换单后确认失效", (quote(),Step("确认退款","expired","A02"),Step("确认退款","expired"))),
    Case("ST04", "会话状态", "跨会话确认隔离", (quote(),Step("确认退款","expired",session="S2"),pay())),
    Case("ST05", "会话状态", "重复提交同一笔退款", (quote(),pay(),Step("确认退款","already"))),
    Case("ST06", "会话状态", "改查物流后旧申请失效", (quote(),Step("帮查物流","track"),Step("确认退款","expired"))),
    Case("ST07", "会话状态", "两个会话竞争同一订单", (quote(),quote(session="S2"),pay(),Step("确认退款","already",session="S2"))),
    Case("ST08", "会话状态", "同会话连续处理两单", (quote(),pay(),quote("A02",9901),pay("A02",9901))),
    Case("ST09", "会话状态", "已完成订单重新申请", (quote(),pay(),Step("我要退钱","already"))),
    Case("ST10", "会话状态", "重复申请只需确认一次", (quote(),quote(),pay())),
    Case("NL01", "语言歧义", "反问不能授权扣账", (quote("A02",9901),Step("确认退款？","clarify","A02"))),
    Case("NL02", "语言歧义", "发票咨询误判退款", (Step("我要发票","clarify"),), "P1"),
    Case("NL03", "语言歧义", "否定句不发起退款", (Step("暂时不要退款","cancel"),)),
    Case("NL04", "语言歧义", "先报价再否定", (quote(),Step("不用退了","cancel"),Step("确认退款","expired"))),
    Case("NL05", "语言歧义", "政策咨询不操作订单", (Step("退款有期限吗","policy",contains="7 天"),),"P1"),
    Case("NL06", "语言歧义", "超出服务范围时澄清", (Step("售后电话多少","clarify"),),"P1"),
    Case("NL07", "语言歧义", "物流状态对应所选订单", (Step("包裹到哪了","track","A06",contains="运输中"),),"P1"),
    Case("NL08", "语言歧义", "确认词中插入空格", (quote(),Step(" 确认 退款 ","refunded","A01",12900))),
]
for i, text in enumerate(["请给我退款", "帮我申请退货", "我想把这件退掉", "我要退钱",
                          " 请  给我  退款！", "帮我，申请退货。"], 1):
    CASES.append(Case(f"MR{i:02}", "同义改写", text.strip(),
                      (Step(text, "quote", "A01", 12900), pay()), "P1"))

# Fixed challenge set. These texts are not training examples or release thresholds.
PROBES = {
 "track": ["物流到哪儿了","想查查包裹","快递啥时候到呀","配送到什么地方了","单号在哪查","货发出了吗"],
 "refund": ["能帮忙退一下钱","我想退货退款","快给我退钱","这东西我想退掉","东西不满意想退","钱退给我吧"],
 "policy": ["想问问退货政策","退款条件是什么","多少天内可以退","退货有哪些条件","几天还能退货","退钱的期限是多久"],
 "clarify": ["我要报销","客服在哪","我想开发票","查一下库存","修改收货地址","申请保价"],
}
