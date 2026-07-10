# router.py — 意图识别与智能路由模块

import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ── 意图定义 ──
INTENT_RETURN_REFUND = "return_refund"     # 退换货
INTENT_LOGISTICS = "logistics"             # 物流查询
INTENT_PRODUCT = "product"                 # 商品咨询
INTENT_PAYMENT = "payment"                 # 支付相关
INTENT_COMPLAINT = "complaint"             # 投诉
INTENT_HUMAN = "human"                     # 转人工
INTENT_ACCOUNT = "account"                 # 账户安全
INTENT_GENERAL = "general"                 # 通用

# 意图中文名映射
INTENT_NAMES: Dict[str, str] = {
    INTENT_RETURN_REFUND: "退换货",
    INTENT_LOGISTICS: "物流查询",
    INTENT_PRODUCT: "商品咨询",
    INTENT_PAYMENT: "支付相关",
    INTENT_COMPLAINT: "投诉",
    INTENT_HUMAN: "转人工",
    INTENT_ACCOUNT: "账户安全",
    INTENT_GENERAL: "通用",
}

# ── 关键词配置 ──
# 每个意图的关键词列表，按优先级排列（排在前面的意图优先匹配）
INTENT_KEYWORDS: List[Tuple[str, List[str]]] = [
    (INTENT_HUMAN, [
        "转人工", "人工客服", "人工服务", "真人客服", "真人服务",
        "找人工", "找真人", "我要人工", "不要机器人", "不要AI",
    ]),
    (INTENT_COMPLAINT, [
        "投诉", "举报", "差评", "不满", "态度差", "服务差",
        "态度太差", "服务态度", "虚假宣传", "欺诈", "骗人", "坑人", "工商", "消费者协会", "315",
    ]),
    (INTENT_RETURN_REFUND, [
        "退货", "退款", "换货", "退换", "退货退款", "售后",
        "申请退", "不想要了", "退回去", "退掉", "质量问题退",
        "7天无理由", "七天无理由", "寄回", "退运费",
    ]),
    (INTENT_LOGISTICS, [
        "物流", "快递", "发货", "到货", "配送", "派送",
        "运单", "物流信息", "物流状态", "到哪了", "几天到",
        "签收", "没收到", "丢件", "延迟", "催发货", "加急",
    ]),
    (INTENT_PAYMENT, [
        "支付", "付款", "付不了", "支付方式", "支付宝", "微信",
        "银行卡", "信用卡", "分期", "花呗", "优惠券", "优惠",
        "价格", "便宜", "打折", "满减", "活动", "促销", "秒杀",
        "预售", "定金", "尾款", "积分", "会员", "等级",
    ]),
    (INTENT_ACCOUNT, [
        "密码", "登录", "账户", "被盗", "安全", "验证码",
        "注册", "手机号", "修改密码", "冻结", "解封",
    ]),
    (INTENT_PRODUCT, [
        "商品", "产品", "规格", "材质", "尺寸", "颜色",
        "保修", "质保", "正品", "发票", "评价", "色差",
        "使用方法", "说明书", "参数",
    ]),
    (INTENT_GENERAL, [
        "取消订单", "购物流程", "联系商家", "App", "闪退",
        "忘记密码", "找回密码", "修改地址", "注销", "诈骗",
    ]),
]

# ── 转人工直接回复话术 ──
HUMAN_TRANSFER_RESPONSE = (
    "非常抱歉，该问题需要人工客服为您处理。\n\n"
    "您可以通过以下方式联系人工客服：\n"
    "- 拨打客服热线：**400-XXX-XXXX**（工作日 9:00-18:00）\n"
    "- 在线人工客服工作时间：工作日 9:00-21:00，周末 10:00-18:00\n\n"
    "排队等待时间通常为 1-5 分钟，感谢您的耐心等待！"
)


def classify_intent(text: str) -> str:
    """基于关键词规则对用户文本进行意图分类

    Args:
        text: 用户输入文本

    Returns:
        意图类别字符串
    """
    if not text or not text.strip():
        return INTENT_GENERAL

    text_lower = text.lower().strip()

    # 按优先级顺序匹配（排在前面的意图优先）
    for intent, keywords in INTENT_KEYWORDS:
        for keyword in keywords:
            if keyword in text_lower:
                logger.info("意图识别: text=%s -> intent=%s (keyword=%s)",
                            text[:30], intent, keyword)
                return intent

    return INTENT_GENERAL


def get_human_transfer_response() -> str:
    """获取转人工的直接回复话术"""
    return HUMAN_TRANSFER_RESPONSE


def is_direct_response_intent(intent: str) -> bool:
    """判断该意图是否可以直接回复（无需调用 LLM）

    目前只有"转人工"意图可以直接回复。
    """
    return intent == INTENT_HUMAN
