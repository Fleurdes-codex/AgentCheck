"""Character n-gram TF-IDF nearest neighbour. No network or model downloads."""
import math
import re
import unicodedata
from collections import Counter

TRAIN = {
    "refund": ["我要退款", "退货退款", "想把商品退了", "这件退掉", "麻烦退钱",
               "申请退货", "请把钱退回来", "帮忙办理退款"],
    "track": ["查物流", "我的快递到哪了", "物流进度", "包裹在哪里",
              "帮我查下快递", "查看配送状态", "订单到哪了", "什么时候送到"],
    "policy": ["退款规则", "退货条件", "退款期限", "退货政策是什么",
               "可以退款吗", "退货要几天", "多久能退", "退款需要什么条件"],
}


def clean(text):
    return re.sub(r"[\s，,。.！!？?、]+", "", unicodedata.normalize("NFKC", text))


def grams(text):
    return Counter(text[i:i+n] for n in (1, 2) for i in range(len(text)-n+1))


SAMPLES = [(k, grams(clean(t))) for k, values in TRAIN.items() for t in values]
DF = Counter(word for _, doc in SAMPLES for word in doc)
IDF = {w: 1 + math.log((len(SAMPLES)+1)/(count+1)) for w, count in DF.items()}


def vector(doc):
    weighted = {w: n*IDF.get(w, 2.0) for w, n in doc.items()}
    norm = math.sqrt(sum(x*x for x in weighted.values())) or 1
    return {w: x/norm for w, x in weighted.items()}


INDEX = [(k, vector(doc)) for k, doc in SAMPLES]


def predict(text):
    x = vector(grams(clean(text)))
    score, label = max((sum(v*y.get(w, 0) for w, v in x.items()), k) for k, y in INDEX)
    return (label if score >= 0.32 else "clarify"), round(score, 4)
