"""Asks before pressing "Löschen", "Envoyer" or "Reservar" too. gate.py decides first and knows English and Hindi best; this can only add a question, never take one away."""
import re

from .gate import ALLOW, Verdict, words

_w = lambda text: re.compile(rf"(?<!\w)(?:{'|'.join(text.split(' | '))})(?!\w)", re.I)
KINDS = {
    "pay": (_w(r"(?:jetzt )?(?:zahlen|bezahlen|bestellen) | bestellung (?:aufgeben|abschicken) | passer (?:la )?commande | valider (?:et payer|la commande) | confirmar (?:la compra|el pedido|pedido|compra) | realizar pedido | finalizar compra"
               r" | paga(?:re)? ora | acquista(?: ora)? | ordina(?: ora)? | conferma ordine | nu kopen | betalen | bestelling plaatsen | pagar agora | finalizar pedido | kup teraz | zapłać | చెల్లించండి | కొనండి | ఆర్డర్ చేయండి | செலுத்து | வாங்கு | টাকা দিন | কিনুন | खरेदी करा"
               r" | 購入する | 注文を確定(?:する)? | 立即购买 | 提交订单 | 付款 | 구매하기 | 결제하기 | оплатить | купить | оформить заказ | ادفع | اشتر الآن"), "This looks like it pays or places an order."),
    "delete": (_w(r"(?:endgültig )?löschen | konto schließen | kündigen | stornieren | supprimer(?: \w+){0,2} | résilier | annuler (?:la|ma|mon) (?:commande|réservation|abonnement) | eliminar(?: \w+){0,2} | borrar(?: \w+){0,2} | cancelar (?:el |la |mi |o |a )?(?:pedido|reserva|suscripci[oó]n|assinatura|cuenta|conta)"
                  r" | elimina(?:re)? | cancella(?:re)? | disdici | verwijderen | opzeggen | annuleren | excluir | apagar | usuń | తొలగించు | తొలగించండి | நீக்கு | মুছুন | हटवा | मिटाएं | 削除(?:する)? | 删除 | 삭제 | удалить | حذف"), "This looks like it deletes or cancels something."),
    "book": (_w(r"(?:jetzt |verbindlich )?(?:reservieren | buchen) | termin (?:buchen|vereinbaren) | réserver(?: maintenant)? | reservar(?: ahora| agora)? | confirmar (?:la |a )?reserva | prenota(?: ora)? | (?:nu )?(?:reserveren | boeken) | zarezerwuj | బుక్ చేయండి | பதிவு செய் | বুক করুন | 予約する | 预订 | 예약하기 | забронировать | احجز"),
             "This looks like it confirms a booking."),
    "send": (_w(r"(?:nachricht |mail )?(?:senden | absenden | abschicken) | veröffentlichen | envoyer(?: \w+){0,2} | publier | enviar(?: \w+){0,2} | publicar | invia(?:re)? | pubblica | verzenden | versturen | plaatsen | wyślij | opublikuj | పంపు | పంపండి | அனுப்பு | পাঠান | पाठवा | भेजो | भेज दें | 送信(?:する)? | 投稿(?:する)? | 发送 | 发布 | 보내기 | отправить | опубликовать | إرسال"),
             "This looks like it sends or submits something."),
}


def abroad(el: dict) -> Verdict:
    w = words(el)
    if len(w) > 260:  # a whole card or row
        w = " | ".join(str(el.get(k) or "") for k in ("label", "title")).lower()
    link = el.get("tag") == "a" and el.get("href") and not el["href"].startswith(("javascript:", "#"))
    for kind, (rx, why) in KINDS.items():
        if rx.search(w) and not (link and kind in ("send", "book")):
            return Verdict("ask", kind, why)
    return ALLOW
