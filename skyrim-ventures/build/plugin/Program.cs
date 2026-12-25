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

var main = Menu(0x810, "SKV_MainMenu", "Business Ledger",
    "Dividends to collect: %.0f gold\nShares would sell for: %.0f gold\nDays until next payday: %.0f\nYour gold: %.0f",
    "The Bannered Mare", "Riverwood Trader", "Warmaiden's", "Left Hand Mine", "East Empire Company",
    "Collect dividends", "How this works", "Bank", "Close");
var help = Menu(0x811, "SKV_HelpMenu", "How this works",
    "Buy shares in a business and it pays you a dividend every seven days. Collect dividends here.\n\n" +
    "Share prices move every week. Selling costs a one-tenth broker's fee.\n\n" +
    "A booming business pays double. A business in trouble pays nothing until it recovers or you pay to fix it, and you can't buy its shares until then.\n\n" +
    "Safer: The Bannered Mare, Riverwood Trader.\nRiskier, higher pay: Left Hand Mine, East Empire Company.",
    "Back");
var noGold = Menu(0x812, "SKV_NoGoldMenu", "Business Ledger", "You don't have enough gold for that.", "Back");
var noShares = Menu(0x813, "SKV_NoSharesMenu", "Business Ledger", "You don't own any shares in this business.", "Back");
var soldOut = Menu(0x814, "SKV_SoldOutMenu", "Business Ledger", "You already own every share on offer in this business.", "Back");

string[] bankButtons(string third) => new[] { "Deposit", "Withdraw", third, "How the bank works", "Back" };
string[] amounts(string last) => new[] { "100", "1,000", "10,000", last, "Back" };
var bankMenus = new (string Property, Message Menu)[]
{
    ("BankMenu", Menu(0x850, "SKV_BankMenu", "Bank",
        "Savings: %.0f gold\nYour gold: %.0f", bankButtons("Borrow"))),
    ("LoanMenu", Menu(0x851, "SKV_LoanMenu", "Bank",
        "Savings: %.0f gold\nYou owe: %.0f gold\nDays until it's due: %.0f\nYour gold: %.0f", bankButtons("Repay loan"))),
    ("OverdueMenu", Menu(0x852, "SKV_OverdueMenu", "Bank",
        "Your loan is overdue, and collectors will come for it.\n\nSavings: %.0f gold\nYou owe: %.0f gold\nYour gold: %.0f",
        bankButtons("Repay loan"))),
    ("DepositMenu", Menu(0x853, "SKV_DepositMenu", "Deposit",
        "How much do you want to deposit?\n\nYour gold: %.0f\nSavings: %.0f gold", amounts("Everything"))),
    ("WithdrawMenu", Menu(0x854, "SKV_WithdrawMenu", "Withdraw",
        "How much do you want to withdraw?\n\nSavings: %.0f gold", amounts("Everything"))),
    ("BorrowMenu", Menu(0x855, "SKV_BorrowMenu", "Borrow",
        "How much do you want to borrow?\n\nThe bank adds a fee of 5 gold per 100 now, then interest of 6 per 100 every week. You have at least four weeks to repay.",
        "1,000", "5,000", "10,000", "Back")),
    ("RepayMenu", Menu(0x856, "SKV_RepayMenu", "Repay loan",
        "How much do you want to repay?\n\nYou owe: %.0f gold\nYour gold: %.0f", amounts("As much as I can"))),
    ("HelpMenu", Menu(0x857, "SKV_BankHelpMenu", "How the bank works",
        "Savings earn 1 gold per 100 every week, up to 200 gold a week.\n\n" +
        "You can have one loan at a time. You can repay it early, in full or in part.\n\n" +
        "If a loan is overdue, the bank takes your savings first. If you still owe money, it sends collectors every week. They find you outdoors, and more come each time you refuse. Killing them doesn't clear the debt.",
        "Back")),
    ("CollectorMenu", Menu(0x858, "SKV_CollectorMenu", "Debt collectors",
        "Collectors have tracked you down. They'll leave if you clear at least half of what you owe.\n\nYou owe: %.0f gold\nYour gold: %.0f\nYour shares would sell for: %.0f gold",
        "Pay in full", "Pay half", "Hand over shares", "Refuse and fight")),
    ("NoGoldMenu", noGold),
    ("NoSavingsMenu", Menu(0x859, "SKV_NoSavingsMenu", "Bank", "You don't have any savings.", "Back")),
    ("NoSharesMenu", Menu(0x85A, "SKV_NothingToSeizeMenu", "Debt collectors", "You don't own any shares.", "Back")),
};

(string Id, string Name, string About, string Boom, string Trouble, string Fix)[] businesses =
{
    ("Mare", "The Bannered Mare", "Whiterun's busiest inn. Small but steady returns.",
        "A festival has filled every room.", "Spoiled mead has made the guests ill, and the inn has closed.", "Pay for fresh stock"),
    ("Trader", "Riverwood Trader", "A general store on the road to Whiterun.",
        "Travelers are buying everything on the shelves.", "Thieves have emptied the storeroom.", "Pay to restock"),
    ("Warmaiden", "Warmaiden's", "A Whiterun smithy with a good name.",
        "The war has brought in a large order for swords.", "The forge has cracked and work has stopped.", "Pay to repair the forge"),
    ("Mine", "Left Hand Mine", "An iron mine near Markarth, close to Forsworn country.",
        "The miners have struck a rich vein.", "Forsworn raiders have driven the miners out.", "Pay for mercenaries"),
    ("Company", "East Empire Company", "Shipping out of Solitude. High returns, and pirates to match.",
        "A convoy has arrived loaded with rare goods.", "Pirates have seized the company's ships.", "Pay the ransom"),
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
    trouble.Add(Menu(0x840 + i, $"SKV_{b.Id}Trouble", b.Name,
        $"{b.Trouble} It pays no dividends for now.\n\n" +
        "Shares sell for: %.0f gold\nShares owned: %.0f\nWeeks until it recovers: %.0f\nCost to fix it now: %.0f gold\nYour gold: %.0f",
        b.Fix, "Sell 1", "Sell all", "Back"));
}

var questKey = Own(0x800);
var effectKey = Own(0x801);
var spellKey = Own(0x802);

ScriptObjectProperty Obj(string name, FormKey key) =>
    new() { Name = name, Flags = ScriptProperty.Flag.Edited, Object = key.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 };
ScriptObjectListProperty ObjList(string name, IEnumerable<Message> messages)
{
    var list = new ScriptObjectListProperty { Name = name, Flags = ScriptProperty.Flag.Edited };
    foreach (var m in messages)
        list.Objects.Add(new ScriptObjectProperty { Object = m.FormKey.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 });
    return list;
}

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
