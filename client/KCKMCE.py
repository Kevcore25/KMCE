from KMCEv3 import *

# API key for the KCash Account System. 
# Each server is given its own key by the account server admin
API_KEY = ""

# Server API URL
# This is required for the KCash Account System / KCKMCE
API_SERVER = "https://kmce.kcservers.ca"

class KCKMCE(KMCE):
    """
    KMCE with preset starting tools for the KCash Account System.

    It includes a shop system, a basic balance viewer, and a KCash saver/loader.
    """

    def __init__(self, directory: str = ''):
        super().__init__(directory)
        self.setup_preset_cmds()

    def setup_preset_cmds(self):
        # Get KCMC server
        base = API_SERVER.rstrip('/') + "/v1/accounts"

        def api(method: str, player: str, action: str, amount: int | None = None) -> dict:
            try:
                r = requests.request(
                    method, f"{base}/{player}/{action}",
                    headers={"X-API-Key": API_KEY},
                    json=None if amount is None else {"amount": amount},
                    timeout=5,
                )
                return r.json()
            except (requests.RequestException, ValueError):
                return {"success": False, "reason": "Unable to reach the account server"}

        # Basic .help
        def func(player: str, args: tuple[str]):
            """Shows a list of commands available on this server"""
            for cmd, func in self.chatCommands.items():
                if cmd.startswith('.'):
                    self.tellraw(player, [
                        {"text": f"{cmd}: {func.__doc__}", "color": "light_purple"},
                    ])

        self.chatCommands['.help'] = func

        # Basic .kcash or .bal viewer
        def func(player: str, args: tuple[str]):
            """Shows the views"""
            bal = api("GET", player, "balance").get("output", 0)

            self.tellraw(player, [
                {"text": "\nYour KCash Balance:\nLocally (on this server): ", "color": "light_purple"}, {"score": {"name": player, "objective": "kcash"}, "color": "green"},
                {"text": f"\nGlobally (on your account): ", "color": "light_purple"}, {"text": f"{bal:>,}/1M\n", "color": "green"},
                {"text": "Make sure to regularly .save!\n", "color": "gray", "italic": True}
            ])

        self.chatCommands['.bal'] = self.chatCommands['.kcash'] = func

        # Basic .save 
        def func(player: str, args: tuple[str]):
            """Adds the current local KCash to the global KCash account"""
            bal = self.get_scoreboard(player, "kcash")
            r = api("POST", player, "deposit", bal)
            if r.get('success'):
                self.run(f"scoreboard players set {player} kcash 0")
                self.tellraw(player, [
                    {"text": f"\nSuccessfully uploaded {bal} KCash to your global account!\nYou now have {r.get('output')} global KCash.\n", "color": "green"}
                ])
            else:
                self.tellraw(player, [
                    {"text": f"\nThere was an error saving your account: {r.get('reason')}!\n", "color": "red"}
                ])
        
        self.chatCommands['.save'] = func

        # Basic .load 
        def func(player: str, args: tuple[str]):
            """Transfers the global KCash into local"""
            r = api("POST", player, "transfer")
            if r.get('success'):
                self.run(f"scoreboard players add {player} kcash {r.get('output')}")
                self.tellraw(player, [
                    {"text": f"\nSuccessfully loaded {r.get('output')} KCash to your local account!\n", "color": "green"}
                ])
            else:
                self.tellraw(player, [
                    {"text": f"\nThere was an error loading your account: {r.get('reason')}!\n", "color": "red"}
                ])
        
        self.chatCommands['.load'] = func


        # Shop system 
        def func(player: str, args: tuple[str]):
            """Shows the list of items that can be purchased"""

            # Get balances
            globalBal = api("GET", player, "balance").get("output", 0)
            localBal = self.get_scoreboard(player, "kcash")

            def ceil(num: float):
                if num.is_integer():
                    return int(num)
                else:
                    return int(num) + 1
                
            def compactNum(n: int) -> str:
                if n > 1_000_000:
                    return ">1M"
                if n == 1_000_000:
                    return "1M"
                if n >= 1_000:
                    val = ceil(n / 100.0) / 10.0
                    return f"{int(val)}k" if val.is_integer() else f"{val}k"
                return str(n)

            def compactNumFloor(n: int) -> str:
                if n > 1_000_000:
                    return ">1M"
                if n == 1_000_000:
                    return "1M"
                if n >= 1_000:
                    val = int(n / 100.0) / 10.0
                    return f"{int(val)}k" if val.is_integer() else f"{val}k"
                return str(n)

            # Get page number
            if len(args) > 0 and args[0].isdigit():
                page = int(args[0])
            else:
                page = 1

            # Setup for loop
            ITEMS_PER_PAGE = 5
            startI = (page - 1) * ITEMS_PER_PAGE
            endI = startI + ITEMS_PER_PAGE

            # Check if it exists. If it doesn't, tell the player
            if os.path.exists('shop.yml'):
                with open('shop.yml', 'r') as f:
                    items: dict = yaml.safe_load(f)
            else:
                return self.tellraw(player, {"text": "\nThere is no shop set up on this server!\n", "color": "red"})

            # Send KCash shop heading
            self.tellraw(player, [
                {"text": "========= KCash Shop ==========", "color": "light_purple"},
                {"text": f"\nYou currently have {compactNumFloor(globalBal)} KCash.\n", "color": "gray", "italic": True,
                    "click_event":{"action":"suggest_command","command":f".kcash"}, 
                    "hover_event":{"action":"show_text","value":[{"text": f"{globalBal} Global KCash", "color": "yellow"},{"text": f"\nOr {globalBal+localBal} ({compactNumFloor(globalBal+localBal)}) Total KCash", "color": "gray"}]}
                }
            ])
            
            itemKeys = list(items)
            for i in range(startI, endI):
                # See if it exists. Otherwise, break the for loop
                try:
                    itemID = itemKeys[i]
                except IndexError:
                    break

                item = items[itemID]

                self.tellraw(player, [
                    {"text": item['Name'], "color": "aqua" if item['Stock'] > 0 else "red",
                        "click_event":{"action":"suggest_command","command":f".buy {itemID}"},
                        "hover_event":{"action":"show_text","value":[{"text": item['Description'], "color": "gray"},{"text":f"\nID: {itemID}\nCost: {item['Cost']} | Stock available: {item['Stock']}", "color": "aqua"}]}
                    },
                    {"text": ": ", "color": "green"},
                    {"text": f"{compactNum(item['Cost'])} KCash", "color": ("yellow" if globalBal >= item['Cost'] else "#8c8651"), 
                        "click_event":{"action":"suggest_command","command":f".buy {itemID}"}, 
                        "hover_event":{"action":"show_text","value":[{"text": f"Click here to buy! ({item['Cost']} KCash)", "color": "yellow"},{"text": f"\nCosts {round(item['Cost']/globalBal*100, 1) if globalBal != 0 else 'inf'}% of your balance.", "color": "gray", "italic": True}]}
                    }
                ])

            # Send ending message
            self.tellraw(player, [
                {"text": "======", "color": "light_purple"},
                {"text": " << "} | ({"color": "yellow", "click_event":{"action":"suggest_command","command":f".shop {page - 1}"}} if page > 1 else {"color": "gray"}),
                {"text": f"Pg. {page} out of {len(items) // ITEMS_PER_PAGE + 1}", "color": "light_purple"},
                {"text": " >> "} | ({"color": "yellow", "click_event":{"action":"suggest_command","command":f".shop {page + 1}"}} if page < len(items) // ITEMS_PER_PAGE + 1 else {"color": "gray"}),
                {"text": "======", "color": "light_purple"}
            ])

        self.chatCommands['.shop'] = func

        # Buy item 
        def func(player: str, args: tuple[str]):
            """Purchase an item"""

            if len(args) == 0:
                return self.tellraw(player, {"text": "\nNo Item ID specified!\n", "color": "red"})

            bal = int(api("GET", player, "balance").get("output", 0))
            itemID = args[0]

            if len(args) == 2 and str(args[1]).isdigit():
                amt = int(args[1])
            else:
                amt = 1

            # Check if it exists. If it doesn't, tell the player
            if os.path.exists('shop.yml'):
                with open('shop.yml', 'r') as f:
                    items: dict = yaml.safe_load(f)
            else:
                return self.tellraw(player, {"text": "\nThere is no shop set up on this server!\n", "color": "red"})

            if itemID in items:
                item = items[itemID]
                # Check stock
                if amt > item['Stock']:
                    self.tellraw(player, {"text": f"\n{item['Name']} has ran out of stock!\n" + f"You can only buy up to {item['Stock']} of this item.\n" if item['Stock'] > 0 else "", "color": "red"})

                # Check cost
                elif bal < item['Cost'] * amt:
                    self.tellraw(player, {"text": f"\nYou do not have enough KCash to purchase this item!\nYou need {item['Cost'] - bal} more KCash to buy this item!\n", "color": "red"})

                else:
                    r = api("POST", player, "withdraw", item['Cost']*amt)
                    if r.get('success'):
                        # Run command
                        for i in range(amt):
                            self.run(f"execute as {player} at @s run " + item['Command'])

                        # Remove AMT from stock, and save it
                        item['Stock'] -= amt

                        with open('shop.yml', 'w') as f:
                            yaml.safe_dump(items, f)

                        self.tellraw(player, {"text": f"\nSuccessfully bought {amt} {item['Name']} for {item['Cost']*amt} KCash!\n", "color": "green"})

                    else:
                        self.tellraw(player, [
                            {"text": f"\nThere was an error when making the purchase: {r.get('reason')}!\n", "color": "red"}
                        ])
            else:
                self.tellraw(player, {"text": f"\n{itemID} does not exist!\n", "color": "red"})
        
        self.chatCommands['.buy'] = func