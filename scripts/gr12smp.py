"""
KMCE Script for the KCGr12SMP.
"""

import json
import difflib

# Import KMCE. In 2.0, KMCEv3.py no longer bundles KCKMCE by default,
# however for compatiability, a try-catch is added
try:
    from KCKMCE import *
except ModuleNotFoundError:
    from KMCEv3 import *

kmce: KCKMCE = KCKMCE()

PRICES_FILE = "mcprices.json"

def ceil(num: float):
    if num.is_integer():
        return int(num)
    else:
        return int(num) + 1
    
def compactNum(n: int) -> str:
    if n >= 1_000_000_000:
        return ">1B"
    if n == 1_000_000_000:
        return "1B"
    if n >= 1_000_000:
        val = ceil(n / 100000.0) / 10.0
        return f"{int(val)}M" if val.is_integer() else f"{val}M"
    if n >= 1_000:
        val = ceil(n / 100.0) / 10.0
        return f"{int(val)}k" if val.is_integer() else f"{val}k"
    return str(n)

def compactNumFloor(n: int) -> str:
    if n >= 1_000_000_000:
        return ">1B"
    if n == 1_000_000_000:
        return "1B"
    if n >= 1_000_000:
        val = int(n / 100000.0) / 10.0
        return f"{int(val)}M" if val.is_integer() else f"{val}M"
    if n >= 1_000:
        val = int(n / 100.0) / 10.0
        return f"{int(val)}k" if val.is_integer() else f"{val}k"
    return str(n)

BANNED_KEYWORDS = ["netherite", "nether_star", "heart", "diamond", "enchant", "mace", "core", "elytra", "dragon", "head", "trim", "disc", "shard", "totem", "conduit", "pattern", "beacon", "key", "shulker"]


@kmce.chat_command(".tps")
def get_tps(player: str, args: tuple[str]):
    """
    Return the average TPS of the server
    """

    # Parse tick query
    text = kmce.run('tick query')
    pattern = r"Average time per tick:\s*([\d.]+).*?P50:\s*([\d.]+)ms.*?P95:\s*([\d.]+)ms.*?P99:\s*([\d.]+)ms"
    match = re.search(pattern, text)

    # Define useful functions
    def to_color(mspt: float) -> str:
        """Returns the appropriate colour based on the MSPT"""

        # (mspt threshold, (r, g, b))
        # green at <=50, dark red at >=100
        stops = [
            (50,  (0x00, 0xff, 0x00)),  # green
            (65,  (0xff, 0xff, 0x00)),  # yellow
            (80,  (0xff, 0x80, 0x00)),  # orange
            (100,  (0xff, 0x00, 0x00)), # red
            (125, (0x8b, 0x00, 0x00)),  # dark red
        ]

        if mspt <= stops[0][0]:
            r, g, b = stops[0][1]
        elif mspt >= stops[-1][0]:
            r, g, b = stops[-1][1]
        else:
            for (lo, c1), (hi, c2) in zip(stops, stops[1:]):
                if mspt <= hi:
                    t = (mspt - lo) / (hi - lo)
                    r, g, b = (round(a + (b_ - a) * t) for a, b_ in zip(c1, c2))
                    break

        return f"#{r:02x}{g:02x}{b:02x}"
                
    def toTPS(mspt: float) -> str:
        """Return the TPS version of the MSPT as a str type"""

        return str(round(min(20, 1000 / mspt)))

    tps, low50, low5, low1 = map(float, match.groups())

    kmce.tellraw(player, [{"text": "=== Average Server TPS ===", "color":"light_purple"},
                          {"text": "\nTPS: ", "color":"aqua"}, {"text": f"{toTPS(tps)} ({tps} ms)", "color": to_color(tps)},
                          {"text": "\n50% low: ", "color":"aqua"}, {"text": f"{toTPS(low50)} ({low50} ms)", "color": to_color(low50)},
                          {"text": "\n5% low:  ", "color":"aqua"}, {"text": f"{toTPS(low5)} ({low5} ms)", "color": to_color(low5)},
                          {"text": "\n1% low:  ", "color":"aqua"}, {"text": f"{toTPS(low1)} ({low1} ms)", "color": to_color(low1)}])

def autocorrect(itemID: str) -> str:
    """
    Attempt to autocorrect and/or autocomplete the given item ID string to a matching item ID in the prices file.
    If no such autocorrection / autocompletion can be made, simply return the itemID.

    :param itemID: The given item ID to be fully completed
    """

    with open(PRICES_FILE, 'r') as f:
        prices: dict[str, dict[str, float]] = json.load(f)

    # List of valid item IDs
    items = list(prices) # Example: ["acacia_planks", "stick", "acacia_stairs"]

    # Normalize the query
    query = itemID.strip().lower().removeprefix("minecraft:")

    query = re.sub(r"[\s\-]+", "_", query)
    query = re.sub(r"_+", "_", query).strip("_")
    
    if not query:
        return itemID

    # Replace alternate spellings with the ones Minecraft uses.
    # Needed because e.g. "grey" is about as close to "green" as it is to "gray", so fuzzy matching can't decide
    aliases = {
        "grey": "gray", 
        "colour": "color", 
        "colours": "colors", 
        "armour": "armor"
    }
    itemWords = {iw for i in items for iw in i.split("_")}
    wordRatio = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()

    def resolve_alias(w: str) -> str:
        if w in aliases:
            return aliases[w]
        if w in itemWords or len(w) < 4:
            return w

        # Also allow typos of an alias (greyy -> grey -> gray), but only if the word is
        # closer to that alias than to any real item word (so "gren" stays a typo of "green")
        bestAlias = max(aliases, key=lambda a: wordRatio(w, a))
        aliasScore = wordRatio(w, bestAlias)
        if aliasScore >= 0.8 and aliasScore > max(wordRatio(w, iw) for iw in itemWords):
            return aliases[bestAlias]
        return w

    query = "_".join(resolve_alias(w) for w in query.split("_"))

    # Exact match
    if query in items:
        return query

    def unique(matches: list[str]) -> str | None:
        return matches[0] if len(matches) == 1 else None

    words = query.split("_")

    # Same words, different order
    match = unique([i for i in items if sorted(i.split("_")) == sorted(words)])
    if match:
        return match

    # Unique prefix 
    match = unique([i for i in items if i.startswith(query)])
    if match:
        return match

    # Every word is a prefix of a word in the item (
    def word_prefix_match(item: str) -> bool:
        itemWords = item.split("_")
        return all(any(iw.startswith(w) for iw in itemWords) for w in words)

    match = unique([i for i in items if word_prefix_match(i)])
    if match:
        return match

    # Same as above, but each word may also contain a typo 
    def word_close(w: str, iw: str) -> bool:
        if iw.startswith(w):
            return True
        if len(w) < 4: # Too short to safely fuzzy match
            return False
        ratio = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
        # Compare against the whole word and against a prefix of the same length (to allow autocomplete)
        return ratio(w, iw) >= 0.8 or ratio(w, iw[:len(w)]) >= 0.8

    def fuzzy_word_match(item: str) -> bool:
        itemWords = item.split("_")
        return all(any(word_close(w, iw) for iw in itemWords) for w in words)

    match = unique([i for i in items if fuzzy_word_match(i)])
    if match:
        return match

    # Fuzzy typo correction (diamnd -> diamond)
    close = difflib.get_close_matches(query, items, n=2, cutoff=0.8)
    if len(close) == 1:
        return close[0]
    if len(close) == 2:
        ratio = lambda x: difflib.SequenceMatcher(None, query, x).ratio()
        if ratio(close[0]) - ratio(close[1]) >= 0.05:
            return close[0]

    return itemID

@kmce.chat_command(".mcinfo")
def mcinfo(player: str, args: tuple[str]):
    """
    Obtain the price info of a Minecraft ID if requested.

    Otherwise, return information about the mcshop and mcbuy commands.
    """

    kcoins = kmce.get_scoreboard(player, 'kcoins')
    if len(args) == 0:
        return kmce.tellraw(player, {"text": f"This is the MC Shop Info command.\nYou can search any MC item by its ID (e.g. .mcinfo oak_planks) for its sell/buy price.\n\nYou currently have {compactNumFloor(kcoins)}/1M KCoins.\n\nYou can buy items using .mcbuy (.mcbuy diamond 64)\nGain KCoins by selling items! (e.g. .mcsell iron_block 100)\nYou can also buy KCoins: 1 KCash = 100 KCoins (.buykcoins 1)", "color": "light_purple"})
    
    itemID = autocorrect('_'.join(args).lower())

    with open(PRICES_FILE, 'r') as f:
        items = json.load(f)

    if itemID not in items:
        return kmce.tellraw(player, {"text": f"'{itemID}' is not a valid MC item!", "color": "red"})

    banned = False
    for kw in BANNED_KEYWORDS:
        if kw in itemID:
            banned = True
            break

    buyPrice = round(items[itemID]['unit_buy'] * 200)
    sellPrice = round(items[itemID]['unit_sell'] * (20 if banned else 10))

    kmce.tellraw(player, {"text": f"{itemID.replace('_', ' ').title()} Info:\n  Buy Price: {compactNum(buyPrice) if not banned else 'N/A'} KCoins/item\n  Sell Price: {compactNumFloor(sellPrice)} KCoins/item\n\nYou currently have {compactNumFloor(kcoins)} KCoins.", "color": "light_purple"})

@kmce.chat_command(".mcbuy")
def mcbuy(player: str, args: list[str]):
    """
    Buy an item with KCoins given its Minecraft item ID
    """

    if len(args) == 0:
        return kmce.tellraw(player, {"text": f"You need to specify an item ID!\nFormat: .mcbuy <item ID> [amount]", "color": "red"})

    # Args is arbritary - get the last arg and determine whether it is a int. 
    # If it isn't, set count to 1

    if args[-1].isdigit():
        count = max(0, int(args[-1])) # While .isdigit shouldn't accept negative numbers, add max(0, ...) just in case
        userItemID = '_'.join(args[:-1]) # empty if only 1 arg
    else:
        userItemID = '_'.join(args)
        count = 1

    kcoins = kmce.get_scoreboard(player, 'kcoins')
    itemID = autocorrect('_'.join(userItemID).lower())

    with open(PRICES_FILE, 'r') as f:
        items = json.load(f)

    if itemID not in items:
        return kmce.tellraw(player, {"text": f"'{itemID}' is not a valid MC item!", "color": "red"})
    
    # Signal requirement
    if "no elements" in kmce.run(f'data get entity {player} active_effects[{{id:"minecraft:haste"}}]'):
        return kmce.tellraw(player, [{"text": f"You need to have a ", "color": "red"},{"text": f"Signal", "color": "red", "italic": True}, {"text": f" to use this feature!\nGet a signal by having the Haste effect from a beacon.", "color": "red", "italic": False}])

    for kw in BANNED_KEYWORDS:
        if kw in itemID:
            return kmce.tellraw(player, {"text": f"'{itemID}' is not allowed to be bought!", "color": "red"})
 
    buyPrice = round(items[itemID]['unit_buy'] * 200)

    if kcoins < buyPrice*count:
        return kmce.tellraw(player, {"text": f"You do not have enough KCoins!\nYou need {buyPrice*count} KCoins.", "color": "red"})

    kmce.run(f"give {player} {itemID} {count}")
    kmce.run(f"scoreboard players remove {player} kcoins {buyPrice*count}")
    
    return kmce.tellraw(player, {"text": f"Successfully bought {count} {itemID.replace('_',' ').title()}s for {buyPrice*count} KCoins.", "color": "green"})


@kmce.chat_command(".mcsell")
def mcsell(player: str, args: list[str]):
    """
    Sell items and gain KCoins given its Minecraft item ID
    """
    if len(args) == 0:
        return kmce.tellraw(player, {"text": f"You need to specify an item ID!\nFormat: .mcbuy <item ID> [amount]", "color": "red"})
    
    # Args is arbritary - get the last arg and determine whether it is a int. 
    # If it isn't, set count to 1

    if args[-1].isdigit():
        count = max(0, int(args[-1])) # While .isdigit shouldn't accept negative numbers, add max(0, ...) just in case
        userItemID = '_'.join(args[:-1]) # empty if only 1 arg
    else:
        userItemID = '_'.join(args)
        count = 1

    itemID = autocorrect('_'.join(args[:-1]).lower())

    with open(PRICES_FILE, 'r') as f:
        items = json.load(f)

    if itemID not in items:
        return kmce.tellraw(player, {"text": f"'{itemID}' is not a valid MC item!", "color": "red"})

    # Signal requirement
    if "no elements" in kmce.run(f'data get entity {player} active_effects[{{id:"minecraft:haste"}}]'):
        return kmce.tellraw(player, [{"text": f"You need to have a ", "color": "red"},{"text": f"Signal", "color": "red", "italic": True}, {"text": f" to use this feature!\nGet a signal by having the Haste effect from a beacon.", "color": "red", "italic": False}])

    banned = False
    for kw in BANNED_KEYWORDS:
        if kw in itemID:
            banned = True
            break

    sellPrice = round(items[itemID]['unit_sell'] * (20 if banned else 10))

    try:
        amtOfItems = int(kmce.run(f"clear {player} {itemID} 0").split('Found ')[1].split(" matching")[0])
    except IndexError:
        amtOfItems = 0

    if count == -1:
        count = amtOfItems

    if amtOfItems < count:
        return kmce.tellraw(player, {"text": f"You do not have enough of this item!\nYou only have {amtOfItems} {itemID.replace('_',' ').title()}s!", "color": "red"})

    kmce.run(f"clear {player} {itemID} {count}")
    kmce.run(f"scoreboard players add {player} kcoins {min(1_000_000, sellPrice*count)}")
    kmce.run(f"scoreboard players set @a[scores={{kcoins=1000000..}}] kcoins 1000000")
    
    return kmce.tellraw(player, {"text": f"Successfully sold {count} {itemID.replace('_',' ').title()}s for {sellPrice*count} KCoins.", "color": "green"})

@kmce.chat_command(".buykcoins")
def buykcoins(player: str, args: tuple[str]):
    """
    DEPRECATED: Use `.buy kcoins` instead.

    Buy KCoins with KCash.
    """
    if len(args) == 0:
        return kmce.tellraw(player, {"text": f"You need to specify the number of KCash to spend!\n1 KCash = 100 KCoins\nFormat: .buykcoins <amount>", "color": "red"})

    if not args[0].isdigit() or int(args[0]) <= 0:
        return kmce.tellraw(player, {"text": f"The amount must be an integer above 0!", "color": "red"})
    
    amt = int(args[0])

    if kmce.get_scoreboard(player, 'kcash') < amt:
        return kmce.tellraw(player, {"text": f"You do not have enough local KCash!\nNote: KCash used here is local. Use .load to convert your Global KCash into Local versions", "color": "red"})

    kmce.run(f"scoreboard players add {player} kcoins {amt*10}")
    kmce.run(f"scoreboard players remove {player} kcash {amt}")
    kmce.run(f"scoreboard players set @a[scores={{kcoins=1000000..}}] kcoins 1000000")

    return kmce.tellraw(player, {"text": f"Successfully converted {amt} KCash into {amt*10} KCoins.", "color": "green"})

kmce.start()