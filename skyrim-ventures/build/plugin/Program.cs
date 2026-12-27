// Generates SkyrimVentures.esp. Usage: dotnet run -- <output path>
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Plugins.Records;
using Mutagen.Bethesda.Skyrim;

var modKey = ModKey.FromNameAndExtension("SkyrimVentures.esp");
var skyrim = ModKey.FromNameAndExtension("Skyrim.esm");
var mod = new SkyrimMod(modKey, SkyrimRelease.SkyrimSE);
// Light plugin: does not use up one of the 254 full plugin slots.
mod.ModHeader.Flags |= SkyrimModHeader.HeaderFlag.Small;
mod.ModHeader.Author = "Skyrim Ventures";

FormKey Vanilla(uint id) => new(skyrim, id);
var gold = Vanilla(0x00000F);
var player = Vanilla(0x000014);
// LvlBanditMelee1H, a levelled NPC that scales with the player
var bandit = Vanilla(0x03DECB);
// CrimeFactionWhiterun, CrimeFactionReach, CrimeFactionHaafingar, CrimeFactionRift
var crimeFactions = new[] { Vanilla(0x0267EA), Vanilla(0x02816C), Vanilla(0x029DB0), Vanilla(0x02816B) };
var voiceSlot = Vanilla(0x025BEE);

// FormIDs are pinned so that later versions keep working with existing saves.
FormKey Own(uint id) => new(modKey, id);

Message Menu(uint id, string editorId, string title, string text, params string[] buttons)
{
    var m = new Message(Own(id), SkyrimRelease.SkyrimSE)
    {
        EditorID = editorId,
        Name = title,
        Description = text,
        Flags = Message.Flag.MessageBox,
    };
    foreach (var b in buttons) m.MenuButtons.Add(new MessageButton { Text = b });
    mod.Messages.Add(m);
    return m;
}

var main = Menu(0x810, "SKV_MainMenu", "Business shares",
    "Dividends to collect: %.0f gold\nShares would sell for: %.0f gold\nDays until next payday: %.0f\nYour gold: %.0f",
    "The Bannered Mare", "Riverwood Trader", "Warmaiden's", "Left Hand Mine", "East Empire Company",
    "Collect dividends", "How this works", "Back");
// SKV_LedgerQuest looks these up by ID. The caravan is only offered when a Khajiit is near.
const string frontText = "Dividends to collect: %.0f gold\nShares would sell for: %.0f gold\nYour gold: %.0f";
string[] frontButtons = { "Business shares", "Land and farms", "Investment property", "Bank", "Taxes", "Who to see", "Close" };
Menu(0x815, "SKV_FrontMenu", "Business Ledger", frontText, frontButtons.Prepend("Khajiit caravan").ToArray());
Menu(0x816, "SKV_FrontMenuNoKhajiit", "Business Ledger", frontText, frontButtons);
Menu(0x817, "SKV_WhoToSee", "Who to see",
    "You can sell, collect and withdraw from anywhere. To buy, stand next to the right person and open the ledger.\n\n" +
    "Shares: the business owner.\nLand and property: the hold's jarl or steward.\nCaravans: any Khajiit.\n" +
    "Savings: any merchant, or a jarl you've done a favor for.\nLoans: the same people.",
    "Back");
var help = Menu(0x811, "SKV_HelpMenu", "How this works",
    "Buy shares from a business's owner, in person, and it pays you a dividend every seven days. Collect dividends or sell here, from anywhere.\n\n" +
    "Share prices move every week. Selling costs a one-tenth broker's fee.\n\n" +
    "A booming business pays double. A business in trouble pays nothing until it recovers or you pay to fix it, and you can't buy its shares until then.\n\n" +
    "Safer: The Bannered Mare, Riverwood Trader.\nRiskier, higher pay: Left Hand Mine, East Empire Company.",
    "Back");
var noGold = Menu(0x812, "SKV_NoGoldMenu", "Business Ledger", "You don't have enough gold for that.", "Back");
var noShares = Menu(0x813, "SKV_NoSharesMenu", "Business Ledger", "You don't own any shares in this business.", "Back");
var soldOut = Menu(0x814, "SKV_SoldOutMenu", "Business Ledger", "You already own every share on offer in this business.", "Back");

string[] bankButtons(string fifth) => new[]
{
    "Deposit with merchant", "Deposit with jarl", "Withdraw from merchant", "Withdraw from court", fifth, "How the bank works", "Back",
};
const string balances = "Savings with merchants: %.0f gold\nSavings with jarls: %.0f gold\n";
string[] amounts(string last) => new[] { "100", "1,000", "10,000", last, "Back" };
var bankMenus = new (string Property, Message Menu)[]
{
    ("BankMenu", Menu(0x850, "SKV_BankMenu", "Bank",
        balances + "Your gold: %.0f", bankButtons("Borrow"))),
    ("LoanMenu", Menu(0x851, "SKV_LoanMenu", "Bank",
        balances + "You owe: %.0f gold\nDays until it's due: %.0f\nYour gold: %.0f", bankButtons("Repay loan"))),
    ("OverdueMenu", Menu(0x852, "SKV_OverdueMenu", "Bank",
        "Your loan is overdue, and collectors will come for it.\n\n" + balances + "You owe: %.0f gold\nYour gold: %.0f",
        bankButtons("Repay loan"))),
    ("DepositMenu", Menu(0x853, "SKV_DepositMenu", "Deposit",
        "How much do you want to deposit?\n\nYour gold: %.0f\nSavings: %.0f gold", amounts("Everything"))),
    ("WithdrawMenu", Menu(0x854, "SKV_WithdrawMenu", "Withdraw",
        "How much do you want to withdraw?\n\nSavings: %.0f gold", amounts("Everything"))),
    ("BorrowMenu", Menu(0x855, "SKV_BorrowMenu", "Borrow",
        "How much do you want to borrow?\n\nYour lender adds a fee of 5 gold per 100 now, then interest of 6 per 100 every week. You have at least four weeks to repay.",
        "1,000", "5,000", "10,000", "Back")),
    ("RepayMenu", Menu(0x856, "SKV_RepayMenu", "Repay loan",
        "How much do you want to repay?\n\nYou owe: %.0f gold\nYour gold: %.0f", amounts("As much as I can"))),
    ("HelpMenu", Menu(0x857, "SKV_BankHelpMenu", "How the bank works",
        "Merchants pay 1 gold per 100 a week, up to 200. Every four weeks there's a 1 in 10 chance that a corrupt merchant takes a fifth or more of it.\n\n" +
        "Jarls pay 2 gold per 100 a week, up to 400, and your gold is safe. You must have done that jarl a favor first.\n\n" +
        "Deposit and borrow in person. Withdraw and repay from anywhere.\n\n" +
        "If a loan is overdue, your savings are taken first. After that, collectors come every week, and more come each time you refuse. Killing them doesn't clear the debt.",
        "Back")),
    ("CollectorMenu", Menu(0x858, "SKV_CollectorMenu", "Debt collectors",
        "Collectors have tracked you down. They'll leave if you clear at least half of what you owe.\n\nYou owe: %.0f gold\nYour gold: %.0f\nYour shares would sell for: %.0f gold",
        "Pay in full", "Pay half", "Hand over shares", "Refuse and fight")),
    ("NoGoldMenu", noGold),
    ("NoSavingsMenu", Menu(0x859, "SKV_NoSavingsMenu", "Bank", "You don't have any savings.", "Back")),
    ("NoSharesMenu", Menu(0x85A, "SKV_NothingToSeizeMenu", "Debt collectors", "You don't own any shares.", "Back")),
};

(string Id, string Name, string About, string Boom, string Trouble, string Fix, string Owner)[] businesses =
{
    ("Mare", "The Bannered Mare", "Whiterun's busiest inn. Small but steady returns.",
        "A festival has filled every room.", "Spoiled mead has made the guests ill, and the inn has closed.", "Pay for fresh stock", "Hulda or Ysolda in Whiterun"),
    ("Trader", "Riverwood Trader", "A general store on the road to Whiterun.",
        "Travelers are buying everything on the shelves.", "Thieves have emptied the storeroom.", "Pay to restock", "Lucan or Camilla Valerius in Riverwood"),
    ("Warmaiden", "Warmaiden's", "A Whiterun smithy with a good name.",
        "The war has brought in a large order for swords.", "The forge has cracked and work has stopped.", "Pay to repair the forge", "Adrianne or Ulfberth in Whiterun"),
    ("Mine", "Left Hand Mine", "An iron mine near Markarth, close to Forsworn country.",
        "The miners have struck a rich vein.", "Forsworn raiders have driven the miners out.", "Pay for mercenaries", "Skaggi or Sosia at the mine"),
    ("Company", "East Empire Company", "Shipping out of Solitude. High returns, and pirates to match.",
        "A convoy has arrived loaded with rare goods.", "Pirates have seized the company's ships.", "Pay the ransom", "Vittoria Vici in Solitude or Orthus Endario in Windhelm"),
};

var normal = new List<Message>();
var boom = new List<Message>();
var trouble = new List<Message>();
for (uint i = 0; i < businesses.Length; i++)
{
    var b = businesses[i];
    const string numbers =
        "Share price: %.0f gold\nSells for: %.0f gold\nWeekly dividend per share: about %.0f gold\n" +
        "Shares owned: %.0f of %.0f\nYour gold: %.0f";
    string[] trade = { "Buy 1", "Buy up to 5", "Sell 1", "Sell up to 5", "Sell all", "Back" };
    normal.Add(Menu(0x820 + i, $"SKV_{b.Id}Normal", b.Name, $"{b.About}\n\n{numbers}", trade));
    boom.Add(Menu(0x830 + i, $"SKV_{b.Id}Boom", b.Name, $"{b.Boom} Dividends are doubled for now.\n\n{numbers}", trade));
    var away = $"\n\nTo buy shares, see {b.Owner}.";
    Menu(0x8D0 + i, $"SKV_{b.Id}NormalAway", b.Name, $"{b.About}\n\n{numbers}{away}", trade[2..]);
    Menu(0x8E0 + i, $"SKV_{b.Id}BoomAway", b.Name, $"{b.Boom} Dividends are doubled for now.\n\n{numbers}{away}", trade[2..]);
    trouble.Add(Menu(0x840 + i, $"SKV_{b.Id}Trouble", b.Name,
        $"{b.Trouble} It pays no dividends for now.\n\n" +
        "Shares sell for: %.0f gold\nShares owned: %.0f\nWeeks until it recovers: %.0f\nCost to fix it now: %.0f gold\nYour gold: %.0f",
        b.Fix, "Sell 1", "Sell all", "Back"));
}

(string Id, string Name, string About, string Stages, string Raid, string Fix, string Seller)[] plots =
{
    ("Farm", "Plains Farm", "Open farmland outside Whiterun.",
        "Level 1: wheat fields. Level 2: a barn and livestock. Level 3: a mill.",
        "Bandits have burned the fields.", "Pay to replant", "Whiterun's jarl or steward"),
    ("Timber", "Timber Lot", "Pine forest above Riverwood.",
        "Level 1: a logging camp. Level 2: a sawmill. Level 3: a carpenter's yard.",
        "Wolves and bandits have driven the loggers off.", "Pay to clear the woods", "Whiterun's jarl or steward"),
    ("Orchard", "Honey Orchard", "Birch woods and meadows near Riften.",
        "Level 1: apple trees. Level 2: beehives. Level 3: a meadery.",
        "Thieves have wrecked the hives and stripped the trees.", "Pay to replace them", "the Rift's jarl or steward, in Riften"),
    ("Quarry", "Stone Quarry", "Bare rock in the hills near Markarth.",
        "Level 1: a stone pit. Level 2: a crane and masons. Level 3: a silver seam.",
        "The Forsworn have taken the quarry.", "Pay for mercenaries", "the Reach's jarl or steward, in Markarth"),
    ("Vineyard", "Vineyard", "Sheltered slopes outside Solitude.",
        "Level 1: young vines. Level 2: a winery. Level 3: a cellar that supplies the Blue Palace.",
        "Raiders have smashed the casks and cut the vines.", "Pay to rebuild", "Haafingar's jarl or steward, in Solitude"),
};
var forSale = new List<Message>();
var owned = new List<Message>();
var guarded = new List<Message>();
var raided = new List<Message>();
for (uint i = 0; i < plots.Length; i++)
{
    var p = plots[i];
    const string figures =
        "Level: %.0f of 3\nWeekly income: about %.0f gold\nBuilding weeks left: %.0f\n" +
        "Next level costs: %.0f gold\nNext level earns: about %.0f gold a week\n";
    const string sells = "\nLand prices here: up %.0f percent so far";
    const string tail = "\nSells for: %.0f gold\nYour gold: %.0f";
    var offer = $"{p.About}\n{p.Stages}\n\nPrice: %.0f gold, up %.0f percent so far\nLevel 1 costs: %.0f gold\n" +
        "Level 1 earns: about %.0f gold a week\nLevel 3 earns: about %.0f gold a week\nYour gold: %.0f";
    var unguardedText = $"{p.Stages}\n\n{figures}Guards would cost: %.0f gold a week{sells}{tail}";
    var guardedText = $"{p.Stages}\n\n{figures}Guards cost: %.0f gold a week{sells}{tail}";
    var toBuild = $"\n\nTo develop it, see {p.Seller}.";
    forSale.Add(Menu(0x870 + i, $"SKV_{p.Id}ForSale", p.Name, offer, "Buy this land", "Back"));
    owned.Add(Menu(0x880 + i, $"SKV_{p.Id}Owned", p.Name, unguardedText, "Develop", "Hire guards", "Sell", "Back"));
    guarded.Add(Menu(0x890 + i, $"SKV_{p.Id}Guarded", p.Name, guardedText, "Develop", "Dismiss guards", "Sell", "Back"));
    Menu(0x900 + i, $"SKV_{p.Id}ForSaleAway", p.Name, $"{offer}\n\nTo buy it, see {p.Seller}.", "Back");
    Menu(0x910 + i, $"SKV_{p.Id}OwnedAway", p.Name, unguardedText + toBuild, "Hire guards", "Sell", "Back");
    Menu(0x920 + i, $"SKV_{p.Id}GuardedAway", p.Name, guardedText + toBuild, "Dismiss guards", "Sell", "Back");
    raided.Add(Menu(0x8A0 + i, $"SKV_{p.Id}Raided", p.Name,
        $"{p.Raid} The land earns nothing for now.\n\nLevel: %.0f of 3\nWeeks until it recovers: %.0f\n" +
        $"Cost to fix it now: %.0f gold{tail}", p.Fix, "Sell", "Back"));
}
var landMenus = new (string Property, Message Menu)[]
{
    ("LandMenu", Menu(0x860, "SKV_LandMenu", "Land and farms",
        "Income to collect: %.0f gold\nExpected each week: about %.0f gold\nYour gold: %.0f",
        plots.Select(p => p.Name).Concat(new[] { "Collect income", "How land works", "Back" }).ToArray())),
    ("HelpMenu", Menu(0x861, "SKV_LandHelpMenu", "How land works",
        "Buy and develop land in person, with the hold's jarl or steward. Bare land earns nothing. Develop it to level 1 and it pays you every seven days. Levels 2 and 3 pay much more. Building takes one week, then two, then three.\n\n" +
        "Raiders can stop work for two to four weeks. You can pay to fix the damage at once. Guards make raids much rarer, and their wages come out of the income.\n\n" +
        "Land slowly gains value, whether you own it or not. Selling returns three quarters of what the land is worth and what you spent on building.", "Back")),
    ("NoGoldMenu", noGold),
    ("NoIncomeMenu", Menu(0x862, "SKV_NoIncomeMenu", "Land and farms", "There is no income to collect yet.", "Back")),
    ("BusyMenu", Menu(0x863, "SKV_BusyMenu", "Land and farms", "The builders are still working on the last job.", "Back")),
    ("FullMenu", Menu(0x864, "SKV_FullMenu", "Land and farms", "This land is fully developed.", "Back")),
    ("ConfirmSellMenu", Menu(0x865, "SKV_ConfirmSellMenu", "Land and farms",
        "Sell this land and everything on it for %.0f gold?", "Sell it", "Keep it")),
};

const string trip = "Your stake: %.0f gold\nDays until it returns: %.0f\nWinnings to collect: %.0f gold\nYour gold: %.0f";
var caravanMenus = new (string Property, Message Menu)[]
{
    ("IdleMenu", Menu(0x8B0, "SKV_CaravanMenu", "Khajiit caravan",
        "\"This one knows roads that others fear. Will you share the risk, and the gold?\"\n\n" +
        "Across Skyrim: 7 days, pays 2 to 3 times your stake. More than half are lost.\n" +
        "To Cyrodiil: 14 days, pays 3 to 5 times. About 7 in 10 are lost.\n" +
        "To Elsweyr: 28 days, pays 5 to 10 times. About 5 in 6 are lost.\n\n" +
        "Winnings to collect: %.0f gold\nYour gold: %.0f",
        "Across Skyrim", "To Cyrodiil", "To Elsweyr", "Collect winnings", "How caravans work", "Back")),
    ("RoadMenu", Menu(0x8B1, "SKV_CaravanRoad", "Khajiit caravan",
        "Your caravan is on the road.\n\n" + trip, "Collect winnings", "How caravans work", "Back")),
    ("StakeMenu", Menu(0x8B3, "SKV_CaravanStake", "Khajiit caravan",
        "How much will you stake? The caravan will be gone for %.0f days, and you can't get your gold back once it leaves.\n\nYour gold: %.0f",
        "500", "1,000", "2,500", "5,000", "Back")),
    ("HelpMenu", Menu(0x8B4, "SKV_CaravanHelp", "How caravans work",
        "Any friendly Khajiit can arrange a caravan or pay out your winnings. You can back one caravan at a time, and you can't call it back once it leaves. The longer the trip, the bigger the payout and the bigger the risk.\n\n" +
        "If it returns, your winnings are kept for you, stake included.\n\n" +
        "If it's lost, you lose your whole stake. Bandits, corrupt guards, crooked partners, dragons and blizzards all take their share.", "Back")),
    ("NoGoldMenu", noGold),
    ("NothingMenu", Menu(0x8B5, "SKV_CaravanNothing", "Khajiit caravan", "There are no winnings to collect.", "Back")),
};

const string bills = "Whiterun: %.0f gold\nThe Reach: %.0f gold\nHaafingar: %.0f gold\nThe Rift: %.0f gold\n\n";
string[] taxButtons = { "Pay everything", "Pay Whiterun", "Pay the Reach", "Pay Haafingar", "Pay the Rift", "How taxes work", "Back" };
var taxMenus = new (string Property, Message Menu)[]
{
    ("ClearMenu", Menu(0x8C0, "SKV_TaxClear", "Taxes",
        "You don't owe any taxes.\n\nDays until the next bill: %.0f\nIt would be about: %.0f gold\nYour gold: %.0f", "How taxes work", "Back")),
    ("DueMenu", Menu(0x8C1, "SKV_TaxDue", "Taxes",
        "You owe:\n" + bills + "Days left to pay: %.0f\nYour gold: %.0f", taxButtons)),
    ("OverdueMenu", Menu(0x8C2, "SKV_TaxOverdue", "Taxes",
        "Your taxes are overdue, and your bounty is growing.\n\nYou owe:\n" + bills + "Your gold: %.0f", taxButtons)),
    ("HelpMenu", Menu(0x8C3, "SKV_TaxHelp", "How taxes work",
        "Every four weeks, jarls tax the shares and land you own in their hold at 1 gold for every 40 they're worth. You have two weeks to pay.\n\n" +
        "If you don't, the jarl adds to your bounty in that hold every week until you do. Paying the tax stops the bounty growing, but you still have to settle the bounty itself with a guard.\n\n" +
        "Savings and caravans aren't taxed.", "Back")),
    ("NoGoldMenu", noGold),
    ("NothingDueMenu", Menu(0x8C4, "SKV_TaxNothingDue", "Taxes", "You don't owe that hold anything.", "Back")),
};

var questKey = Own(0x800);
var effectKey = Own(0x801);
var spellKey = Own(0x802);

ScriptObjectProperty Obj(string name, FormKey key) =>
    new() { Name = name, Flags = ScriptProperty.Flag.Edited, Object = key.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 };
ScriptObjectListProperty KeyList(string name, IEnumerable<FormKey> keys)
{
    var list = new ScriptObjectListProperty { Name = name, Flags = ScriptProperty.Flag.Edited };
    foreach (var key in keys)
        list.Objects.Add(new ScriptObjectProperty { Object = key.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 });
    return list;
}
ScriptObjectListProperty ObjList(string name, IEnumerable<Message> messages) => KeyList(name, messages.Select(m => m.FormKey));

var questScript = new ScriptEntry { Name = "SKV_LedgerQuest" };
questScript.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", player), Obj("Gold001", gold), Obj("LedgerPower", spellKey),
    Obj("MainMenu", main.FormKey), Obj("HelpMenu", help.FormKey), Obj("NoGoldMenu", noGold.FormKey),
    Obj("NoSharesMenu", noShares.FormKey), Obj("SoldOutMenu", soldOut.FormKey),
    ObjList("NormalMenus", normal), ObjList("BoomMenus", boom), ObjList("TroubleMenus", trouble),
});
var quest = new Quest(questKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_LedgerQuest",
    Name = "Skyrim Ventures",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
quest.VirtualMachineAdapter.Scripts.Add(questScript);
mod.Quests.Add(quest);

var bankScript = new ScriptEntry { Name = "SKV_BankQuest" };
bankScript.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", player), Obj("Gold001", gold), Obj("LedgerQuest", questKey), Obj("CollectorBase", bandit),
});
foreach (var (property, menu) in bankMenus) bankScript.Properties.Add(Obj(property, menu.FormKey));
// SKV_LedgerQuest looks this quest up by ID 0x803.
var bank = new Quest(Own(0x803), SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_BankQuest",
    Name = "Skyrim Ventures Bank",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
bank.VirtualMachineAdapter.Scripts.Add(bankScript);
mod.Quests.Add(bank);

var estateScript = new ScriptEntry { Name = "SKV_EstateQuest" };
estateScript.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", player), Obj("Gold001", gold),
    ObjList("ForSaleMenus", forSale), ObjList("OwnedMenus", owned),
    ObjList("GuardedMenus", guarded), ObjList("TroubleMenus", raided),
});
foreach (var (property, menu) in landMenus) estateScript.Properties.Add(Obj(property, menu.FormKey));
// SKV_LedgerQuest looks this quest up by ID 0x804.
var estate = new Quest(Own(0x804), SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_EstateQuest",
    Name = "Skyrim Ventures Estate",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
estate.VirtualMachineAdapter.Scripts.Add(estateScript);
mod.Quests.Add(estate);

var caravanScript = new ScriptEntry { Name = "SKV_CaravanQuest" };
caravanScript.Properties.AddRange(new ScriptProperty[] { Obj("PlayerRef", player), Obj("Gold001", gold) });
foreach (var (property, menu) in caravanMenus) caravanScript.Properties.Add(Obj(property, menu.FormKey));
// SKV_LedgerQuest looks this quest up by ID 0x805.
var caravan = new Quest(Own(0x805), SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_CaravanQuest",
    Name = "Skyrim Ventures Caravan",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
caravan.VirtualMachineAdapter.Scripts.Add(caravanScript);
mod.Quests.Add(caravan);

var taxScript = new ScriptEntry { Name = "SKV_TaxQuest" };
taxScript.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", player), Obj("Gold001", gold), Obj("LedgerQuest", questKey), Obj("EstateQuest", estate.FormKey),
    KeyList("CrimeFactions", crimeFactions),
});
foreach (var (property, menu) in taxMenus) taxScript.Properties.Add(Obj(property, menu.FormKey));
// SKV_LedgerQuest looks this quest up by ID 0x806.
var taxes = new Quest(Own(0x806), SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_TaxQuest",
    Name = "Skyrim Ventures Taxes",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
taxes.VirtualMachineAdapter.Scripts.Add(taxScript);
mod.Quests.Add(taxes);

FormKey BankMenuKey(string property) => bankMenus.Single(x => x.Property == property).Menu.FormKey;
Quest StartingQuest(uint id, string editorId, string name, params ScriptProperty[] properties)
{
    var entry = new ScriptEntry { Name = editorId };
    entry.Properties.AddRange(properties);
    var q = new Quest(Own(id), SkyrimRelease.SkyrimSE)
    {
        EditorID = editorId,
        Name = name,
        Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
        NextAliasID = 0,
        VirtualMachineAdapter = new QuestAdapter(),
    };
    q.VirtualMachineAdapter.Scripts.Add(entry);
    mod.Quests.Add(q);
    return q;
}

// Looked up by ID 0x807
var peopleQuest = StartingQuest(0x807, "SKV_PeopleQuest", "Skyrim Ventures People",
    Obj("PlayerRef", player),
    Obj("KhajiitRace", Vanilla(0x013745)),
    Obj("MerchantFaction", Vanilla(0x051596)), // JobMerchantFaction
    Obj("JarlFaction", Vanilla(0x050920)),     // JobJarlFaction
    Obj("DragonRising", Vanilla(0x02610C)),    // MQ104
    KeyList("Owners", new uint[]
    {
        0x013BA3, 0x013BAB, // Hulda, Ysolda
        0x01347A, 0x01347B, // Lucan and Camilla Valerius
        0x013BB9, 0x013B9F, // Adrianne Avenicci, Ulfberth War-Bear
        0x0133B8, 0x0133B9, // Skaggi Scar-Face, Sosia Tremellia
        0x01327A, 0x01413B, // Vittoria Vici, Orthus Endario
    }.Select(Vanilla)),
    KeyList("Stewards", new uint[]
    {
        0x013BBA, 0x01A6A2, // Whiterun: Proventus Avenicci, Brill
        0x0133B2, 0x0133B3, // The Reach: Raerek, Reburrus Quintilius
        0x013274, 0x013274, // Haafingar: Falk Firebeard
        0x013349, 0x013362, // The Rift: Anuriel, Hemming Black-Briar
    }.Select(Vanilla)),
    // Falkreath, Eastmarch, the Pale, Hjaalmarch and Winterhold follow the taxed holds
    KeyList("HoldFactions", crimeFactions.Concat(new uint[] { 0x028170, 0x0267E3, 0x02816E, 0x02816D, 0x02816F }.Select(Vanilla))),
    // Favor253, Favor250, Favor252, FreeformRiftenThane, Favor258, Favor254, Favor256, Favor255, Favor257
    KeyList("ThaneQuests", new uint[]
    {
        0x0A2C9E, 0x0A2C86, 0x0A2C9B, 0x065BDF, 0x0A34DE, 0x0A2CA6, 0x0A34D4, 0x0A34CE, 0x0A34D7,
    }.Select(Vanilla)));

(string Id, string Name, string Button, string About, string Seller)[] houses =
{
    ("Whiterun", "Plains District house", "Whiterun", "A sturdy house near the market.", "Whiterun's jarl or steward"),
    ("Reach", "Markarth stone flats", "The Reach", "Dwarven rooms cut into the cliff.", "the Reach's jarl or steward, in Markarth"),
    ("Haafingar", "Solitude townhouse", "Haafingar", "Tall windows, close to the Blue Palace.", "Haafingar's jarl or steward, in Solitude"),
    ("Rift", "Riften canal lodgings", "The Rift", "Cheap rooms above the canal.", "the Rift's jarl or steward, in Riften"),
    ("Falkreath", "Falkreath cottage", "Falkreath", "Quiet, with a view of the graveyard.", "Falkreath's jarl or steward"),
    ("Eastmarch", "Windhelm row house", "Eastmarch", "Thick walls and an old hearth.", "Eastmarch's jarl or steward, in Windhelm"),
    ("Pale", "Dawnstar boarding house", "The Pale", "Bunks for sailors and miners.", "the Pale's jarl, in Dawnstar"),
    ("Hjaalmarch", "Morthal lake cabin", "Hjaalmarch", "Damp, but the fishing is good.", "Hjaalmarch's jarl or steward, in Morthal"),
    ("Winterhold", "Winterhold lodge", "Winterhold", "Rooms for the College's visitors.", "Winterhold's jarl or steward"),
};
var houseForSale = new List<FormKey>();
var houseAway = new List<FormKey>();
var houseOwned = new List<FormKey>();
for (uint i = 0; i < houses.Length; i++)
{
    var h = houses[i];
    var offer = $"{h.About}\n\nPrice: %.0f gold, up %.0f percent so far\nRent: %.0f gold a week\nYour gold: %.0f";
    houseForSale.Add(Menu(0x940 + i, $"SKV_{h.Id}House", h.Name, offer, "Buy it", "Back").FormKey);
    houseAway.Add(Menu(0x950 + i, $"SKV_{h.Id}HouseAway", h.Name, $"{offer}\n\nTo buy it, see {h.Seller}.", "Back").FormKey);
    houseOwned.Add(Menu(0x960 + i, $"SKV_{h.Id}HouseOwned", h.Name,
        $"{h.About}\n\nYou paid: %.0f gold\nWorth now: %.0f gold\nPrices here: up %.0f percent so far\nRent: %.0f gold a week\n" +
        "Weeks until new tenants: %.0f\nSells for: %.0f gold\nYour gold: %.0f", "Sell", "Back").FormKey);
}

// Looked up by ID 0x809
StartingQuest(0x809, "SKV_RealtyQuest", "Skyrim Ventures Property",
    Obj("PlayerRef", player), Obj("Gold001", gold),
    Obj("JarlFaction", Vanilla(0x050920)), Obj("StewardFaction", Vanilla(0x050922)),
    KeyList("HoldFactions", crimeFactions.Concat(new uint[] { 0x028170, 0x0267E3, 0x02816E, 0x02816D, 0x02816F }.Select(Vanilla))),
    KeyList("Stewards", new uint[]
    {
        0x013BBA, 0x01A6A2, // Whiterun: Proventus Avenicci, Brill
        0x0133B2, 0x0133B3, // The Reach: Raerek, Reburrus Quintilius
        0x013274, 0x013274, // Haafingar: Falk Firebeard
        0x013349, 0x013362, // The Rift: Anuriel, Hemming Black-Briar
        0x013659, 0x013659, // Falkreath: Nenya
        0x014135, 0x014135, // Eastmarch: Jorleif
        0x013613, 0x013613, // The Pale: Bulfrek, the jarl's servant
        0x0135E7, 0x0135E7, // Hjaalmarch: Aslfur
        0x01C182, 0x01C182, // Winterhold: Malur Seloth
    }.Select(Vanilla)),
    KeyList("ForSaleMenus", houseForSale), KeyList("AwayMenus", houseAway), KeyList("OwnedMenus", houseOwned),
    Obj("HomeMenu", Menu(0x970, "SKV_RealtyMenu", "Investment property",
        "Rent to collect: %.0f gold\nExpected each week: %.0f gold\nYour property would sell for: %.0f gold\nYour gold: %.0f",
        houses.Take(5).Select(h => h.Button).Concat(new[] { "More holds", "Collect rent", "How property works", "Back" }).ToArray()).FormKey),
    Obj("MoreMenu", Menu(0x971, "SKV_RealtyMore", "Investment property", "Which hold?",
        houses.Skip(5).Select(h => h.Button).Append("Back").ToArray()).FormKey),
    Obj("HelpMenu", Menu(0x972, "SKV_RealtyHelp", "How property works",
        "Each hold has one house to buy, in person, from its jarl or steward. You can't move in: tenants live there and pay you rent every seven days.\n\n" +
        "Prices rise by about 1 percent a week, whether you own the house or not, and rent rises with them. Some weeks prices dip.\n\n" +
        "Tenants sometimes leave, and the house then stands empty for a week or two. Selling pays nine tenths of what the house is worth.\n\n" +
        "Whiterun, the Reach, Haafingar and the Rift tax property.", "Back").FormKey),
    Obj("NoGoldMenu", noGold.FormKey),
    Obj("NoRentMenu", Menu(0x973, "SKV_NoRent", "Investment property", "There is no rent to collect yet.", "Back").FormKey),
    Obj("ConfirmSellMenu", Menu(0x974, "SKV_ConfirmSellHouse", "Investment property", "Sell this house for %.0f gold?", "Sell it", "Keep it").FormKey));

// Looked up by ID 0x808
StartingQuest(0x808, "SKV_CourtQuest", "Skyrim Ventures Court",
    Obj("PlayerRef", player), Obj("Gold001", gold), Obj("BankQuest", bank.FormKey), Obj("PeopleQuest", peopleQuest.FormKey),
    Obj("HomeMenu", BankMenuKey("BankMenu")), Obj("LoanMenu", BankMenuKey("LoanMenu")), Obj("OverdueMenu", BankMenuKey("OverdueMenu")),
    Obj("DepositMenu", BankMenuKey("DepositMenu")), Obj("WithdrawMenu", BankMenuKey("WithdrawMenu")), Obj("HelpMenu", BankMenuKey("HelpMenu")),
    Obj("NoGoldMenu", noGold.FormKey), Obj("NoSavingsMenu", BankMenuKey("NoSavingsMenu")),
    Obj("NeedMerchantMenu", Menu(0x930, "SKV_NeedMerchant", "Bank", "There's no merchant here. Stand next to one and open your ledger again.", "Back").FormKey),
    Obj("NeedJarlMenu", Menu(0x931, "SKV_NeedJarl", "Bank", "There's no jarl here. Stand next to a jarl you've done a favor for and open your ledger again.", "Back").FormKey),
    Obj("NeedTrustMenu", Menu(0x932, "SKV_NeedTrust", "Bank", "This jarl doesn't trust you enough yet. Do a favor or a quest for them first.", "Back").FormKey),
    Obj("NeedLenderMenu", Menu(0x933, "SKV_NeedLender", "Bank", "There's no one here to lend you gold. See a merchant, or a jarl you've done a favor for.", "Back").FormKey));

var effectScript = new ScriptEntry { Name = "SKV_LedgerEffect" };
effectScript.Properties.Add(Obj("LedgerQuest", questKey));
var effect = new MagicEffect(effectKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_LedgerEffect",
    Name = "Business Ledger",
    Description = "Buy and sell shares, and collect your dividends.",
    Flags = MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.NoArea | MagicEffect.Flag.NoHitEvent,
    Archetype = new MagicEffectArchetype(MagicEffectArchetype.TypeEnum.Script),
    CastType = CastType.FireAndForget,
    TargetType = TargetType.Self,
    CastingSoundLevel = SoundLevel.Silent,
    VirtualMachineAdapter = new VirtualMachineAdapter(),
};
effect.VirtualMachineAdapter.Scripts.Add(effectScript);
mod.MagicEffects.Add(effect);

var spell = new Spell(spellKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "SKV_LedgerPower",
    Name = "Business Ledger",
    Type = SpellType.LesserPower,
    CastType = CastType.FireAndForget,
    TargetType = TargetType.Self,
    Flags = SpellDataFlag.ManualCostCalc,
    BaseCost = 0,
};
spell.EquipmentType.SetTo(voiceSlot);
spell.Effects.Add(new Effect { BaseEffect = effectKey.ToNullableLink<IMagicEffectGetter>(), Data = new EffectData() });
mod.Spells.Add(spell);

// 1.71 plugins do not load on game versions before 1.6.1130, and nothing here needs 1.71.
mod.ModHeader.Stats.Version = 1.7f;
mod.BeginWrite.ToPath(args[0]).WithNoLoadOrder().Write();
Console.WriteLine($"Wrote {args[0]}");
