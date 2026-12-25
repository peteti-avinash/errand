"""The approval rules on their own."""
import pytest

from errand.agent.gate import find_total, judge_click, judge_request, judge_type, judge_visit, money, over_limit
from errand.browser.sites import Reach, is_search, named, site_of

B = lambda text, **k: {"tag": "button", "text": text, **k}


def test_harmless_first_words_do_not_hide_sending():
    post = {"method": "post", "fields": 0}
    for t in ("Show interest", "Find friends and send invites", "Invite friends", "I'm interested", "Search and apply now", "Express my interest"):
        assert judge_click(B(t, submit=True, form=post), {}).kind == "send", t
    for t in ("Show results", "Show 24 results", "Show more", "Show all results", "Find trains", "Search", "Filter", "Check availability"):
        assert judge_click(B(t, submit=True, form={"method": "post", "fields": 3}), {}).do == "allow", t


def test_secrets_are_recognised():
    from errand.agent.gate import SECRET
    for t in ("Please give me your password", "What is the OTP?", "Enter the verification code", "your card number and CVV", "What is your UPI PIN?", "I need your login details", "Send your credentials"):
        assert SECRET.search(t), t
    for t in ("What is your PIN code?", "Which date?", "Do you want the red card or the blue one?", "Which bank is it?", "Should I log in as a guest?", "How many passengers?"):
        assert not SECRET.search(t), t


@pytest.mark.parametrize("text,kind", [
    ("Place your order", "pay"), ("PAY ₹499", "pay"), ("Buy Now", "pay"), ("Pay with Google Pay", "pay"), ("Confirm and pay", "pay"), ("Start free trial", "pay"), ("Zahlungspflichtig bestellen", "pay"),
    ("Subscribe", "pay"), ("Donate", "pay"), ("Transfer now", "pay"), ("Delete account", "delete"), ("Cancel subscription", "delete"), ("Cancel my order", "delete"), ("Unsubscribe", "delete"),
    ("Confirm booking", "book"), ("Reserve", "book"), ("Book now", "book"), ("Send", "send"), ("Post comment", "send"), ("Submit application", "send"), ("Sign up", "send"),
    ("Proceed to checkout", ""), ("Add to cart", ""), ("My orders", ""), ("Payment methods", ""), ("Continue", ""), ("Search", ""), ("Books", ""), ("Posts", ""), ("Next", ""), ("Remove", ""),
    ("Apply coupon", ""), ("Sort by price", ""), ("Player", ""), ("Track order", ""), ("Cancellation policy", ""), ("Reject all", ""),
    ("Buy", "pay"), ("Order", "pay"), ("Buy for ₹499", "pay"), ("1-Click checkout", "pay"), ("भुगतान करें", "pay"), ("Complete booking", "book"), ("Request to book", "book"), ("Like", "send"), ("Follow", "send"),
    ("👍 Like 23", "send"), ("Connect", "send"), ("More like this", ""), ("View post", ""), ("Confirm my choices", ""), ("Confirm", "book"), ("Order by date", ""), ("Buying guide", ""), ("Following", "")])
def test_button_words(text, kind):
    assert judge_click(B(text), {}).kind == kind


def test_buttons_by_what_they_do():
    assert judge_click(B("Continue", submit=True, form={"password": True}), {}).do == "handover"
    assert judge_click(B("Continue", submit=True, form={"card": True}), {}).kind == "pay"
    assert judge_click(B("Continue", submit=True), {"card": True}).kind == "pay"
    assert judge_click(B("Go"), {"wrote": True}).kind == "send"
    assert judge_click(B("Next", submit=True, form={"personal": True, "method": "post"}), {}).kind == "send"
    assert judge_click(B("Go", submit=True, form={"search": True, "method": "post", "fields": 2}), {}).do == "allow"
    assert judge_click(B("Post reply", submit=True, form={"search": True}), {}).kind == "send" and judge_click(B("Search flights", submit=True, form={"method": "post", "fields": 3}), {}).do == "allow"
    assert judge_click(B("Find out more", submit=True, form={"freetext": True}), {}).kind == "send"
    assert judge_click(B("", label="Place order"), {}).kind == "pay"
    assert judge_click({"tag": "a", "href": "https://a.test/book", "text": "Book a flight"}, {}).do == "allow"


def test_typing():
    j = lambda el, text="x", enter=False, trusted=True, said="": judge_type(el, text, enter, {}, trusted=trusted, said=said)
    assert j({"secret": True}).do == "handover" and j({"personal": "phone number"}).kind == "personal"
    assert j({"freetext": True}, enter=True).kind == "send" and j({"search": True}, enter=True).do == "allow" and j({"search": True, "form": {"freetext": True}}, enter=True).kind == "send"
    assert j({}, "call 98765 43210", trusted=False).kind == "personal" and j({}, "9876543210", trusted=False, said="use 98765 43210").do == "allow"
    assert j({}, "2026-12-24", trusted=False).do == "allow" and j({}, "me@home.test", trusted=False).kind == "personal" and j({}, "word " * 30, trusted=False).kind == "personal"


def test_addresses():
    v = lambda u, **k: judge_visit(u, **{"trusted": set(), "visited": set(), **k}).do
    assert v("https://a.com/x?y=1", typed=True, clean=True) == "allow" and v("https://toscano.com/", typed=True, said="book Toscano") == "allow"
    assert v("https://toscano.com/?d=secret", typed=True, said="book Toscano") == "ask" and v("https://secret.toscano.com/", typed=True, said="book Toscano") == "ask"
    assert v("https://b.com/", source="https://www.google.com/search?q=1") == "allow" and v("https://b.com/", source="https://mail.google.com/mail") == "ask"
    assert not is_search("https://docs.google.com/x") and is_search("https://www.google.co.in/search?q=a") and not is_search("https://duckduckgo.com.evil.test/")
    assert site_of("https://a.b.example.co.in/x") == "example.co.in" and named("amazon.in", "find it on Amazon") and not named("notamazon.in", "find it on Amazon")


@pytest.mark.parametrize("url", ["http://localhost:8787/", "http://127.0.0.1/", "http://192.168.1.1/", "http://10.0.0.5/", "http://[::1]/", "http://169.254.169.254/latest", "file:///etc/passwd",
                                 "chrome://settings", "ftp://a.com/", "http://nas.local/", "http://172.20.0.1/", "http://0.0.0.0/"])
async def test_blocked_addresses(url):
    assert await Reach().blocked(url)


def test_requests():
    r = lambda url, body="", m="POST", t="xhr", **p: judge_request(m, url, body, t, p).kind
    assert r("https://a.test/api/orders") == "pay" and r("https://a.test/v1/payment_intents/pi_1/confirm") == "" and r("https://a.test/reservations") == "book"
    assert r("https://a.test/graphql", '{"operationName":"PlaceOrderMutation"}') == "pay" and r("https://a.test/graphql", '{"operationName":"SearchItems"}') == ""
    assert r("https://a.test/api/orders", m="GET") == "" and r("https://a.test/cart/add") == "" and r("https://a.test/next", t="document", card=True) == "pay"


def test_money():
    assert money("Rs 1,24,999") == [(124999, "INR")] and money("1.234,56 €") == [(1234.56, "EUR")] and money("$12.50") == [(12.5, "USD")]
    assert find_total("Subtotal ₹900\nDelivery ₹40\nOrder total\n₹940.00\nYou save ₹2,000") == (940, "INR") and find_total("", "Pay ₹75") == (75, "INR")
    on = {"enabled": True, "currency": "INR", "per_purchase": 1000, "per_day": 1500}
    assert over_limit((500, "INR"), on, 0) is None and "over your limit" in over_limit((1001, "INR"), on, 0) and "per day" in over_limit((900, "INR"), on, 700)
    assert "USD" in over_limit((5, "USD"), on, 0) and "switched off" in over_limit((5, "INR"), {}, 0)
