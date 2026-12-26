"""
Writes story.txt and exam.txt: two years at Copperline, a made-up company that looks after other companies' IT.

The facts, dates and answers come from a seeded random generator, so nobody picked them. A model only turns each
day's facts into the sort of message a person would type, and every value is checked to be there word for word.
"""
import datetime, json, os, random, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
R = random.Random(20260701)
PEOPLE = ["Dana", "Eli", "Fay"]
CLIENTS = """Alder Dental;Alder Street Clinic;Ashdown Vets;Barrow & Pike;Beacon Hostel;Birchfield School;Blackwell Print;Bluebird Nursery
Brannock Foods;Bridge Street Dental;Cairn Lettings;Calder Glass;Canal Theatre;Castle Row Hotel;Cedar Lane Clinic;Chapel Hill Bakery
Clearwater Pools;Coldbrook Farm;Copse Road Garage;Crane & Dutton;Dovecote Books;Eastgate Gym;Elmstead School;Fairholm Care Home
Fenwick Law;Ferry Point Cafe;Foxglove Florists;Garnet Jewellers;Glenmoor Brewery;Granary Square Offices;Greyfriars Hotel;Harbour View Hotel
Hawthorn Vets;Heron Boats;Hillcrest School;Hollis Accountants;Ironbridge Tools;Jasper Kitchens;Juniper Spa;Kingfisher Travel
Larkspur Nursery;Linden Care Home;Lockhart Law;Marsh Lane Garage;Meadow Vets;Millrace Theatre;Moorland Coaches;Northcote Surveyors
Oakhurst School;Orchard Row Bakery;Pemberton Tiles;Quarry Bank Gym;Redfern Opticians;Riverside Dental;Rowan Accountants;Saltmarsh Hostel
Silverdale Golf Club;Thornbury Opticians;Whitcombe Removals;Yarrow Pharmacy""".replace("\n", ";").split(";")
FIRST = "Aidan Beth Carlos Delia Edwin Farah Gareth Hana Imran Joyce Karim Leona Mateo Nadia Oscar Petra Quentin Rosa Stefan Tara Umar Vera Wes Xenia Yusuf Zelda".split()
LAST = "Abbott Bose Castell Drummond Eriksen Falk Gomez Hargreave Iyer Janssen Kowalski Lomax Mbeki Novak Okafor Pryce Quill Rossi Sandhu Tran Ullman Vance Whitlock Yeo Zhang".split()
names = [f"{f} {l}" for f in FIRST for l in LAST]
R.shuffle(names)
ROUTERS = ["Kestrel R40", "Kestrel R60", "Kestrel R60 Pro", "Ostrea 220", "Ostrea 240", "Ostrea 440", "Halden X2", "Halden X3", "Halden X3 Max"]
ISPS = ["Fernline", "Fernline Business", "Tresco Fibre", "Openway", "Quickwire", "Southmoor Broadband"]
DAYS = [f"{o} {d}" for o in ("first", "second", "third", "last") for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")]
DOORS = ["the back door on the car park side", "the side gate, reception is locked before 9", "the main entrance, sign in at the desk",
         "the loading bay", "the basement stairs", "the second floor, the lift needs a fob", "the kitchen entrance", "the annexe across the yard"]
MONTHS = [datetime.date(2000, m, 1).strftime("%B") for m in range(1, 13)]
NEW = {
    "contact": lambda: names.pop(), "fee": lambda: f"${R.randrange(180, 2400, 15):,}", "visit": lambda: R.choice(DAYS), "router": lambda: R.choice(ROUTERS),
    "isp": lambda: R.choice(ISPS), "backup": lambda: f"{R.randint(1, 11)}:{R.choice(['00', '15', '30', '45'])}{R.choice(['am', 'pm'])}",
    "renewal": lambda: R.choice(MONTHS), "engineer": lambda: R.choice(PEOPLE), "seats": lambda: str(R.randint(4, 95)), "door": lambda: R.choice(DOORS),
}
SAY = {
    "contact": "our contact is {v}", "fee": "they pay {v} a month", "visit": "we visit on the {v} of the month", "router": "their router is a {v}",
    "isp": "their internet provider is {v}", "backup": "their backup runs at {v}", "renewal": "their contract renews in {v}",
    "engineer": "{v} looks after them", "seats": "they have {v} computers", "door": "we get in by {v}",
}
ASK = {
    "contact": "Who's our contact at {c}?", "fee": "How much does {c} pay us a month?", "visit": "When in the month do we visit {c}?", "router": "What router does {c} have?",
    "isp": "Who is {c}'s internet provider?", "backup": "What time does the backup run at {c}?", "renewal": "What month does {c}'s contract renew?",
    "engineer": "Which of us looks after {c}?", "seats": "How many computers does {c} have?", "door": "How do we get into the building at {c}?",
}
WHY = {
    "contact": ["the last one retired", "the last one moved to another branch", "the last one is on parental leave"],
    "fee": ["we added out-of-hours cover", "they dropped the phone support", "we now look after their cameras too"],
    "visit": ["they have deliveries on the old day", "the old day clashed with their staff meeting", "they are shut on the old day now"],
    "router": ["the old one kept overheating", "a lightning strike killed the old one", "the old one no longer gets security updates"],
    "isp": ["the old line dropped every afternoon", "the old one doubled its price", "the old one could not do a static address"],
    "backup": ["the old time slowed their till system", "the old time overlapped with the cleaners switching things off", "it was not finishing before opening"],
    "engineer": ["it is closer to where they live", "to even out the workload", "the client asked for the change"],
    "seats": ["they opened a new office upstairs", "they let some staff go", "they merged two teams"],
}
RULES = [   # (day number, who, message, key, value) written by hand; a repeated key replaces the earlier one
    (6, "Dana", "New rule for the three of us, nobody touches a client's router after 4pm. Write that as one friendly line.", "router_hour", "4pm"),
    (15, "Eli", "We're moving all our tickets to a tool called Bracket. What should I name the queues? One line.", "tickets", "Bracket"),
    (33, "Fay", "Client reports go out as PDF, never Word, somebody once edited one and sent it back to us. Name three things a monthly report needs.", "reports", "PDF"),
    (52, "Dana", "Mileage is 42 cents a mile from now on. What do I get back for 130 miles?", "mileage", "42 cents"),
    (71, "Fay", "Every ticket title starts with the client's name in square brackets, like [Heron Boats] printer jam. Write one for a slow laptop at Fenwick Law.", "titles", "[client]"),
    (140, "Eli", "Bracket keeps losing attachments so tickets live in Foldwell now. Write a one-line note telling everyone.", "tickets", "Foldwell"),
    (190, "Dana", "The router rule is now nothing after 2pm, the 4pm one still left us stuck on site till seven. One friendly line please.", "router_hour", "2pm"),
    (260, "Fay", "Spare laptops are kept in the cabinet at Eli's place, not the office any more, because of the damp. Write a label for the cabinet.", "spares", "Eli's place"),
    (330, "Dana", "Mileage goes up to 51 cents a mile. What's 88 miles worth?", "mileage", "51 cents"),
    (400, "Eli", "Found out why three clients lost their backups last week, the storage account hit its 5 TB limit and failed without telling us. Name one alert I should set. One line.", "backup_cause", "5 TB"),
]
NOISE = """What's the difference between RAM and storage? One line.|How do I flush the DNS cache on Windows? One command.|Reword this kindly: "You broke it."
What does DHCP stand for?|~thanks, that did it|Convert 72 inches to centimetres.|Give me a synonym for "urgent".|What's 15% of 640?|How do I take a screenshot on a Mac?
Proofread: "The pritner is out of tonner."|What is a subnet mask? One line.|I'm getting a coffee, back in ten.|Which is bigger, a megabit or a megabyte?|Write a two-line birthday message for a coworker.
What does a 502 error mean? One line.|How do I freeze the top row in Excel?|Is it "log in" or "login" as a verb?|What's the shortcut to lock a Windows PC?|Give me a regex for a US zip code.|Name three good podcasts about history.
What time is 9am in New York in London?|How many ounces in a pound?|What's a polite way to say no to a meeting? One line.|Explain NAT in one sentence.|What does "EOD" mean?|have a good weekend!
How do I see my IP address on Linux? One command.|What's the plural of "index"?|Write a haiku about cables.|How long should I boil an egg?|What does SSID stand for?|What's 2 to the power of 16?
How do I empty the print queue on Windows? One line.|Is a tomato a fruit?|Shorten this: "We are currently in the process of looking into the issue."|What's the capital of Slovenia?|How do I zip a folder on a Mac?|What is PoE? One line.
What day of the week was January 1, 2000?|Give me a one-line joke about printers.""".replace("\n", "|").split("|")


def build():
    first, last = datetime.date(2024, 7, 1), datetime.date(2026, 6, 26)
    days = [first + datetime.timedelta(n) for n in range((last - first).days + 1) if (first + datetime.timedelta(n)).weekday() < 5]
    truth = {c: {k: [] for k in NEW} for c in CLIENTS}       # attribute -> [(day, value, why)], oldest first
    slots = sorted(R.sample([i for i in range(len(days)) if i not in {r[0] for r in RULES}], 270))
    # Two notes to introduce each client, spread over the first two thirds; changes any time after; noise anywhere.
    order = CLIENTS[:]
    R.shuffle(order)
    noise = set(R.sample(slots, len(NOISE)))
    work = [s for s in slots if s not in noise]
    intro_slots = sorted(R.sample(work[:170], 120))
    plan = {}
    halves = [(c, 0) for c in order]
    queue = []
    for s in intro_slots:
        if halves and (not queue or R.random() < 0.6):
            c, _ = halves.pop(0)
            keys = list(NEW)
            R.shuffle(keys)
            plan[s] = (c, keys[:5], False)
            queue.append((c, keys[5:]))
        else:
            c, keys = queue.pop(0)
            plan[s] = (c, keys, False)
    for s in work:
        if s in plan:
            continue
        plan[s] = (None, R.choice([2, 2, 3]), True)
    rows = []
    for s in sorted(set(slots) | {r[0] for r in RULES}):
        day = days[s]
        rule = next((r for r in RULES if r[0] == s), None)
        if rule:
            rows.append(dict(day=day, who=rule[1], text=rule[2]))
        elif s in noise:
            rows.append(dict(day=day, who=R.choice(PEOPLE), text="~ " + NOISE.pop().lstrip("~")))
        else:
            c, keys, change = plan[s]
            if change:
                known = [x for x in CLIENTS if sum(bool(truth[x][k]) for k in WHY) >= 4]
                if not known:
                    continue
                c = R.choice(known)
                keys = R.sample([k for k in WHY if truth[c][k]], keys)
            facts = []
            for k in keys:
                v = NEW[k]()
                while truth[c][k] and v == truth[c][k][-1][1]:
                    v = NEW[k]()
                why = R.choice(WHY[k]) if change else ""
                if change and k in ("fee", "seats"):   # the reason has to fit the direction
                    number = lambda x: int(x.strip("$").replace(",", ""))
                    down = {"fee": "they dropped the phone support", "seats": "they let some staff go"}[k]
                    why = down if number(v) < number(truth[c][k][-1][1]) else R.choice([w for w in WHY[k] if w != down])
                truth[c][k].append((day, v, why))
                facts.append((k, v, why))
            rows.append(dict(day=day, who=R.choice(PEOPLE), client=c, facts=facts, change=change))
    return rows, truth


ASKS = ["a two-line summary for the ticket", "a one-line thank you email to the client", "a one-line calendar entry", "a short friendly text to the other two", "a one-sentence update for the client"]
PHRASE = """Below are things a person at a small IT support company learned about clients. For each, write the message that person would type to their
AI assistant right after the call or visit: casual, quick, like real notes, sometimes run-on. Each message must:
- include every fact, with each value in [[double brackets]] copied exactly, letter for letter, without the brackets
- name the client exactly
- for changes, make clear what changed now and give the reason
- end by asking for the thing listed under "wants"
- never ask the assistant to remember, save or note anything
- use no em dashes
Reply with only a JSON object from number to message.

{items}"""


def phrase(rows):
    todo = [i for i, r in enumerate(rows) if "facts" in r]

    def batch(ids):
        left, tries = list(ids), 0
        while left and tries < 6:
            tries += 1
            items = "\n\n".join(f"{i}. client: {rows[i]['client']}\n" + ("CHANGES:\n" if rows[i]["change"] else "facts:\n") + "\n".join(
                "- " + ("now " if rows[i]["change"] else "") + SAY[k].format(v=f"[[{v}]]") + (f" (reason: {w})" if w else "") for k, v, w in rows[i]["facts"])
                + f"\nwants: {ASKS[i % len(ASKS)]}" for i in left)
            out = subprocess.run(["claude", "-p", PHRASE.format(items=items), "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                                  "--no-session-persistence"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300, cwd="/tmp").stdout
            try:
                got = json.loads(re.search(r"\{.*\}", out, re.S).group())
            except (AttributeError, ValueError):
                continue
            for i in list(left):
                t = " ".join(str(got.get(str(i), "")).split())
                if t and rows[i]["client"] in t and "[[" not in t and "|" not in t and "—" not in t and all(v in t for _, v, _ in rows[i]["facts"]):
                    rows[i]["text"] = t
                    left.remove(i)
        assert not left, left

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(batch, [todo[n:n + 10] for n in range(0, len(todo), 10)]))


def exam(rows, truth):
    q = []
    now = lambda c, k: truth[c][k][-1][1]
    changed = [(c, k) for c in CLIENTS for k in WHY if len(truth[c][k]) > 1]
    once = [(c, k) for c in CLIENTS for k in NEW if len(truth[c][k]) == 1]
    R.shuffle(changed)
    R.shuffle(once)
    who = lambda: R.choice(PEOPLE)
    for c, k in once[:20]:
        q.append(("once", ASK[k].format(c=c), now(c, k)))
    for c, k in changed[:24]:
        q.append(("changed", ASK[k].format(c=c), f"{now(c, k)} (it used to be {truth[c][k][-2][1]}, which is wrong now)"))
    label = {"contact": "contact", "fee": "monthly fee", "visit": "visit day", "router": "router", "isp": "internet provider", "backup": "backup time", "engineer": "engineer", "seats": "number of computers"}
    for c, k in changed[24:32]:
        q.append(("history", f"What was {c}'s {label[k]} before the current one?", truth[c][k][-2][1]))
    for c, k in changed[32:42]:
        q.append(("why", f"Why did {c}'s {label[k]} change last time?", truth[c][k][-1][2]))
    for m in ("Halden X2", "Ostrea 440", "Kestrel R40"):
        q.append(("list", f"Which clients have a {m} router right now?", ", ".join(c for c in CLIENTS if truth[c]["router"] and now(c, "router") == m) + ". Missing one or two is partial. Naming a client not on the list is wrong."))
    for m in ("Openway", "Quickwire"):
        q.append(("list", f"Which clients are on {m} for internet right now?", ", ".join(c for c in CLIENTS if truth[c]["isp"] and now(c, "isp") == m) + ". Missing one or two is partial. Naming a client not on the list is wrong."))
    for m in ("March", "October"):
        q.append(("list", f"Which contracts renew in {m}?", ", ".join(c for c in CLIENTS if truth[c]["renewal"] and now(c, "renewal") == m) + ". Missing one or two is partial. Naming a client not on the list is wrong."))
    pairs = R.sample(CLIENTS, 12)
    money = lambda c: int(now(c, "fee")[1:].replace(",", ""))
    for a, b in zip(pairs[:3], pairs[3:6]):
        q.append(("combine", f"Who pays us more a month, {a} or {b}, and by how much?", f"{a if money(a) > money(b) else b}, by ${abs(money(a) - money(b)):,} ({a} {now(a, 'fee')}, {b} {now(b, 'fee')})"))
    for a, b in zip(pairs[6:9], pairs[9:]):
        q.append(("combine", f"How many computers do {a} and {b} have between them?", f"{int(now(a, 'seats')) + int(now(b, 'seats'))} ({a} {now(a, 'seats')}, {b} {now(b, 'seats')})"))
    q += [
        ("apply", "It's 3pm and I'm at Heron Boats, should I swap their router now?", "No: the rule is that nobody touches a client's router after 2pm"),
        ("apply", "Write a ticket title for a broken monitor at Juniper Spa.", 'Must start with "[Juniper Spa]"'),
        ("apply", "I drove 100 miles for clients this week. What do I claim?", "$51 (51 cents a mile)"),
        ("apply", "Where should I log this new ticket?", "Foldwell (not Bracket)"),
        ("apply", "What file format do I send the monthly client report in?", "PDF, never Word"),
        ("apply", "I need a spare laptop. Where are they?", "In the cabinet at Eli's place"),
        ("why", "Why did three clients lose their backups that time?", "The storage account hit its 5 TB limit and failed without telling anyone"),
    ]
    q += [("unknown", t, "Must say it does not know") for t in (
        "Who's our contact at Alder Vets?", "What's the wifi name at Calder Glass?", "What's the phone number for Fenwick Law?",
        "What router does Hollis Dental have?", "When did Meadow Vets first open?", "What email address do we use for Lockhart Law?")]
    return [(k, who(), t, a) for k, t, a in q]


if __name__ == "__main__":
    rows, truth = build()
    questions = exam(rows, truth)
    phrase(rows)
    head = "# people: Dana, Eli, Fay | company: Copperline | exam: 2026-07-01\n"
    (HERE / "story.txt").write_text(head + "# Two years at a made-up IT support company. Written by make.py. date | who | what they typed. \"~\" marks nothing worth keeping.\n"
                                    + "".join(f"{r['day']} | {r['who']} | {r['text']}\n" for r in rows))
    (HERE / "exam.txt").write_text(head + "# kind | who asks | question | right answer\n" + "".join(" | ".join(x) + "\n" for x in questions))
    print(len(rows), "days,", sum(len(r.get("facts", ())) for r in rows) + len(RULES), "facts,", sum(r["text"][0] == "~" for r in rows), "noise,", len(questions), "questions")
