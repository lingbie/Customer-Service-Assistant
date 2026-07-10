# tests/test_router.py — 测试意图识别模块

from router import (
    INTENT_COMPLAINT,
    INTENT_GENERAL,
    INTENT_HUMAN,
    INTENT_LOGISTICS,
    INTENT_PAYMENT,
    INTENT_PRODUCT,
    INTENT_RETURN_REFUND,
    classify_intent,
    is_direct_response_intent,
    get_human_transfer_response,
)


class TestClassifyIntent:
    def test_human_transfer(self):
        assert classify_intent("转人工") == INTENT_HUMAN
        assert classify_intent("我要找人工客服") == INTENT_HUMAN
        assert classify_intent("不要机器人") == INTENT_HUMAN

    def test_complaint(self):
        assert classify_intent("我要投诉") == INTENT_COMPLAINT
        assert classify_intent("你们虚假宣传") == INTENT_COMPLAINT
        assert classify_intent("服务态度差") == INTENT_COMPLAINT

    def test_return_refund(self):
        assert classify_intent("我要退货") == INTENT_RETURN_REFUND
        assert classify_intent("怎么退款") == INTENT_RETURN_REFUND
        assert classify_intent("7天无理由退货") == INTENT_RETURN_REFUND
        assert classify_intent("售后怎么办") == INTENT_RETURN_REFUND

    def test_logistics(self):
        assert classify_intent("快递到哪了") == INTENT_LOGISTICS
        assert classify_intent("什么时候发货") == INTENT_LOGISTICS
        assert classify_intent("物流信息") == INTENT_LOGISTICS
        assert classify_intent("我的快递没收到") == INTENT_LOGISTICS

    def test_payment(self):
        assert classify_intent("支持什么支付方式") == INTENT_PAYMENT
        assert classify_intent("可以用花呗分期吗") == INTENT_PAYMENT
        assert classify_intent("优惠券怎么用") == INTENT_PAYMENT

    def test_product(self):
        assert classify_intent("商品有保修吗") == INTENT_PRODUCT
        assert classify_intent("是正品吗") == INTENT_PRODUCT
        assert classify_intent("可以开发票吗") == INTENT_PRODUCT

    def test_general(self):
        assert classify_intent("你好") == INTENT_GENERAL
        assert classify_intent("今天天气怎么样") == INTENT_GENERAL

    def test_empty_input(self):
        assert classify_intent("") == INTENT_GENERAL
        assert classify_intent("   ") == INTENT_GENERAL

    def test_priority_human_over_others(self):
        # "转人工" 优先级高于其他意图
        assert classify_intent("转人工退货") == INTENT_HUMAN

    def test_priority_complaint_over_return(self):
        # "投诉" 优先级高于退换货
        assert classify_intent("投诉退货问题") == INTENT_COMPLAINT


class TestDirectResponse:
    def test_human_is_direct(self):
        assert is_direct_response_intent(INTENT_HUMAN) is True

    def test_others_not_direct(self):
        assert is_direct_response_intent(INTENT_RETURN_REFUND) is False
        assert is_direct_response_intent(INTENT_GENERAL) is False

    def test_human_response_content(self):
        response = get_human_transfer_response()
        assert "人工客服" in response
        assert "400" in response


class TestIntentNames:
    def test_all_intents_have_names(self):
        from router import INTENT_NAMES
        assert INTENT_NAMES[INTENT_HUMAN] == "转人工"
        assert INTENT_NAMES[INTENT_RETURN_REFUND] == "退换货"
        assert INTENT_NAMES[INTENT_LOGISTICS] == "物流查询"
