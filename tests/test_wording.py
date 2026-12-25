"""What short, casual and misspelt messages lead to, before any model has a say. "model" means that the chat model decides."""
import asyncio

import pytest

from errand.agent.scripts import garbled
from errand.models.base import Reply

# a new chat
FIRST = {
    "browse": """i want to learn guitar, find free courses | latest news in india | can you find me a job as a data analyst | pls compare prices of ps5 | plz do research on ev cars | research about ai tools | summarise this website https://example.com | explain this page
        summarise this page | summarize this website: python.org | analyse this website | explain this page plz
        whats the latest news | today's news on cricket | news about isro | top news pls
        plan a trip from hyderabad to goa | plan my trip to ooty by train on 5 january | plan a trip to goa with flights | trip to hampi for 2 people under 5000
        find jobs for freshers in hyderabad | find me a job in pune | internships for cse students | compare prices of iphone 17 | where is it cheapest to buy a kindle | best price for airpods
        ask gemini what is recursion | ask chatgpt to write a poem | do research on electric scooters | research about solar panels | look into cheap laptops under 40000 | download the latest vlc
        open youtube using account 2 | open yt with acc 1 | use my second account and open gmail | open gmail in account 2 | log in to github | sign in""",
    "5 km is **3.11 miles": "convert 5 km to miles", "2 + 2 = **4**": "2+2 | what is 2 + 2", "I run on your own co": "what can you do | help",  # by the program, without a model
    "model": """plan a trip to goa | plan my trip to ooty on 5 january | plan my trip to ooty for 3 days | give me an itinerary for kerala | i need an itinerary for manali | plan a 2 day trip to hampi | we went on a trip to ooty and it rained | give me a caption for my trip to goa | my teacher asked me to write about solar panels | is learning about history useful | i love learning about space | the news about my cousin made me sad | write a speech on todays news anchors | i think i need a break | she said look into it | make a poem out of this: roses are red violets are blue and i love you | set a password tip | good morning | gm | hlo | hii | kya haal hai | mera naam ravi hai | i want to sleep | i want you to be my friend | explain this: E = mc^2 and why light speed is constant everywhere | wt is ai | i like playing cricket | open ended question examples | what is the best way to learn | how to play chess | my mom said the latest news scared her | sort these numbers 3 1 2 | fix my sentence: i goes to school | 5 names for a cat | every dog has its day | once every 4 years there is a leap year | i study every day | we meet every friday at 5
        teach me about black holes from basics | i would like to learn piano | teach me python | i want to learn guitar | make me a study plan for sql | i want to learn guitar, make a weekly plan | hi | hello | hey errand | thanks | thx bro | ok | yes | no | cool | how are you | why is the sky blue
        explain recursion | what is a trip wire | whats wrong with the word teh | write a poem about rain | translate i am on my way to hindi | i am vegetarian | my shoe size is 9
        our trip to goa was great | the trip to delhi was tiring, write a diary entry | i did research on bees in school | my research on ants got an a
        summarise this: The cell is the basic unit of life. It was discovered in 1665 by Robert Hooke. | summarize this text in 2 lines: Water boils at 100 degrees at sea level, less on a mountain.
        he said compare prices before buying | what does itinerary mean | what does deep dive mean | is it bad to look into the sun | how do i reply to a rude boss
        what should i learn about first, html or css | write a story about a news reader | write a letter about my job search | i lost my job search partner
        write a message to my boss that i am free every monday | how many times a day should i drink water | i go to the gym every morning | what happens every 4 years | the bus runs every 10 minutes | is there a train every hour
        what is an open account | what is account number 2 used for in accounting | difference between a savings account and a current account | my account balance is low
        sing me a song | search for lofi music on it | play the second one | tell me a joke | tell me a story about a stop sign | how do i stop it from hurting | make it shorter | make this formal: gimme the file
        i want to stop smoking | should i cancel the loop line phone | open minded meaning | open source meaning | play on words examples | search engine meaning | go to sleep | go back to sleep | click bait meaning | watch your language""",
    "lookup": "who won the ipl this year | what is the price of gold today | is it going to rain today in chennai | who is the ceo of google | what is the score of the india match | when is the next iphone release date | how much is a ps5",
    "loop": """check bitcoin price evry 5 min | plz check the weather every morning | every day at 6 pm remind me to walk | tell me the time every 2 minutes | every friday remind me about the meeting | in every 10 min check the score | each hour tell me a fact | search for cheap flights to delhi every morning | remind me every day at 7am to study
        every 5 min tell me the time | check gold price every 2 hours | every morning at 8 tell me the news | remind me to drink water every hour | tell me a joke every 1 min | search for new python jobs every day
        evry 10 mins check the score | check the score evry 10 mins | daily at 9 am give me a quote | give me the news daily at 7 | /loop 5m check bitcoin | every monday remind me to pay rent
        every 30 seconds say hi | remind me every 2 hrs to stretch | show me the weather each morning | remind me at 8 every night to take my medicine""",
}
# a chat in which the browser was just used
NEXT = {
    "lookup": "the second one | second one plz | not that one, the third | now the third one | the first one please | the cheapest one",  # the model may name it, otherwise the browser gets it as it is
    "browse": """play | play it | open the next one | go to the next page | show me more | summarise the page | whats the price | is this good | add to cart | proceed to checkout | search again | search something else: arijit singh | scroll down more | click on the first link | read it out | increase the volume | volume up | subscribe to it | gana bajao | agla video chalao | what else is there | how many views does it have | show the reviews | select the blue one | choose the second option | yes play it | ok next | open the comments | filter by 4 stars | close the popup
        search lofi | serch lofi music | seach for shoes | now search for ar rahman songs | play the best video | play teh first one | pla the second video | opn the first one | open the cheapest one | go back | scroll down | click on images
        what does it cost | is it free | who made this video | how long is it | who is the author of this article | pause | pause it | skip the ad | next video | play next | next one | full screen
        add it to the cart | book it | download it | like this video | subscribe | sort by price | filter under 500 | show more results | zoom in | refresh | turn on subtitles | mute it | read the comments
        open google | open instagram | now open gemini and ask it for a poem | summarise it | summarise the video | ab is video ko play karo | search krdo lofi | plz continue | carry on | go on | continue""",
    "I run on your own co": "what can you do",
    "5 × 6 = **30**": "what is 5 times 6", "2 + 2 = **4**": "2+2",
    "model": """wow nice | good job | that was fast | you are great | why did you pick that one | what did you do | i dont like it | tell me about ar rahman | make me a birthday wish for my mom | write a caption | which is better python or java | bye | hmm
        thanks | thank you so much | ok | great | nice | hi | what is recursion | write a poem | translate hello to french | why is the sky blue | tell me a joke | i am vegetarian
        write an email to my teacher about being sick | good night | lol | ok thanks""",
}
STOPS = "stop | stop it | stop the loop | cancel the loop | stop the loops | stop this loop pls | stop reminding me | stop the reminder | end the loop | stop checking | stop all loops | pls stop | stop now | stop that | cancel it | enough, stop | delete the loop | turn off the loop | stop telling me jokes | no more jokes"


def each(table: str) -> list[str]:
    return [" ".join(x.split()) for line in table.splitlines() for x in line.split(" | ") if x.strip()]


@pytest.fixture
def lead(core, monkeypatch):
    async def go(text: str, before: list = ()) -> str:
        got = []

        async def browse(chat, task, said, **k):
            got.append("lookup" if got == ["model"] else "browse")
            got.append((k.get("skill") or {}).get("name", ""))
            return "done"

        async def call(job, messages, **k):
            got.append("model")
            await k["on_text"]("Fine.")
            return Reply(text="Fine.", model="fake", provider="local")
        monkeypatch.setattr(core, "_browse", browse)
        core.router.call = call
        core.db.run("DELETE FROM loops")
        chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
        for role, content, meta in before:
            core.add_message(chat, role, content, **meta)
        core.send(chat, text)
        await asyncio.gather(*core.turns.values())
        if core.db.one("SELECT 1 FROM loops WHERE chat_id=?", chat):
            return "loop"
        return "lookup" if "lookup" in got else got[0] if got else core.messages(chat)[-1]["content"][:20]
    return go


async def test_a_first_message(core, lead):
    core.accounts.add("Work")
    wrong = [f"{t!r} led to {r}, not {want}" for want, table in FIRST.items() for t in each(table) if (r := await lead(t)) != want and (want, r) != ("lookup", "browse")]  # straight to the web is a lookup without the detour
    assert not wrong, "\n" + "\n".join(wrong)


async def test_a_message_after_a_web_task(core, lead):
    before = [("user", "open youtube", {}), ("assistant", "YouTube is open.", {"run": 1, "status": "done"})]
    wrong = [f"{t!r} led to {r}, not {want}" for want, table in NEXT.items() for t in each(table) if (r := await lead(t, before)) != want]
    assert not wrong, "\n" + "\n".join(wrong)


async def test_the_many_ways_to_stop_a_loop(core, lead):
    wrong = []
    for t in each(STOPS):
        chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
        core.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(?,'tell me a joke','auto',60,9e9,1)", chat)
        core.send(chat, t)
        await asyncio.gather(*core.turns.values())
        if core.db.one("SELECT active FROM loops WHERE chat_id=?", chat)["active"]:
            wrong.append(t)
    assert not wrong, wrong


async def test_a_loop_without_a_number_asks_for_one(core, lead):
    assert await lead("every x min check my flight") == "How often? Put a num"


@pytest.mark.parametrize("text,lang", [
    ("మీరు తెలుగులో couvent్ చేయాలి అని అనుకుంటున్నాను", "Telugu"), ("నువ్వు తెలుగులో లేavao లేయర్ కావాలి", "Telugu"), ("సరిపోయే లేಯర్ రాస్తాను ఇప్పుడు", "Telugu"), ("ఈ మధ్యтета నీకు మరో విషయాలు", "Telugu"), ("అనుకుంటున్నాను.ありがとう. ధన్యవాదాలు", "Telugu"),
    ("WhatsAppలో మెసేజ్ పంపండి, 2 రోజులు సెలవు కావాలి", ""), ("గౌరవనీయులైన అయ్యా, నాకు జ్వరం వచ్చింది. [పేరు]", ""), ("In Telugu: శుభోదయం, in Kannada: ಶುಭೋದಯ, in Hindi: सुप्रभात", ""), ("मुझे बुखार है। दो दिन की छुट्टी चाहिए।", ""), ("Hello there", "")])
def test_a_language_that_the_model_cannot_write(text, lang):
    assert garbled(text) == lang
