// Generates SkyrimRenown.esp. Usage: dotnet run -- <output path>
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

var modKey = ModKey.FromNameAndExtension("SkyrimRenown.esp");
var skyrim = ModKey.FromNameAndExtension("Skyrim.esm");
var mod = new SkyrimMod(modKey, SkyrimRelease.SkyrimSE);
mod.ModHeader.Flags |= SkyrimModHeader.HeaderFlag.Small;
FormKey Vanilla(uint id) => new(skyrim, id);
FormKey Own(uint id) => new(modKey, id);

FormKey Menu(uint id, string editorId, string title, string text, params string[] buttons)
{
    var m = new Message(Own(id), SkyrimRelease.SkyrimSE) { EditorID = editorId, Name = title, Description = text, Flags = Message.Flag.MessageBox };
    foreach (var b in buttons) m.MenuButtons.Add(new MessageButton { Text = b });
    mod.Messages.Add(m);
    return m.FormKey;
}
ScriptObjectProperty Obj(string name, FormKey key) =>
    new() { Name = name, Flags = ScriptProperty.Flag.Edited, Object = key.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 };
ScriptObjectListProperty List(string name, IEnumerable<FormKey> keys)
{
    var list = new ScriptObjectListProperty { Name = name, Flags = ScriptProperty.Flag.Edited };
    foreach (var key in keys) list.Objects.Add(new ScriptObjectProperty { Object = key.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1 });
    return list;
}

// One perk for each 100 renown; the script gives the player only the highest.
var perks = new List<FormKey>();
for (uint i = 1; i <= 10; i++)
{
    var perk = new Perk(Own(0x810 + i), SkyrimRelease.SkyrimSE)
    {
        EditorID = $"RNR_Prices{i * 5:00}",
        Name = $"Renown: {i * 5} percent better prices",
        Description = "Merchants know your name.",
        NumRanks = 1,
        Playable = false,
        Hidden = true,
    };
    foreach (var (point, value) in new[]
    {
        (APerkEntryPointEffect.EntryType.ModBuyPrices, 1f - 0.05f * i),
        (APerkEntryPointEffect.EntryType.ModSellPrices, 1f + 0.05f * i),
    })
        perk.Effects.Add(new PerkEntryPointModifyValue
        {
            EntryPoint = point, Modification = PerkEntryPointModifyValue.ModificationType.Multiply, Value = value,
            PerkConditionTabCount = 2, // perk owner, target
        });
    mod.Perks.Add(perk);
    perks.Add(perk.FormKey);
}

(string Name, string Text)[] ranks =
{
    ("Evil", "Mothers hush their children when you pass."),
    ("Villain", "People step out of your way, and not from respect."),
    ("Outlaw", "Shopkeepers count their stock after you leave."),
    ("Neutral", "People haven't made up their minds about you."),
    ("Respected", "Folk nod to you in the street."),
    ("Hero", "Bards sing about you, and some of it is true."),
    ("Saint", "People leave flowers where you've slept."),
};
string[] buttons = { "Clear a bounty", "Deeds counted", "How this works", "Close" };
var alone = new List<FormKey>();
var withJarl = new List<FormKey>();
for (uint i = 0; i < ranks.Length; i++)
{
    var (name, line) = ranks[i];
    var text = $"{line}\n\nRenown: %.0f of 1000\nPrices: %.0f percent better\nReputation: %.0f ({name})\nTotal bounty: %.0f gold\nYour gold: %.0f";
    alone.Add(Menu(0x830 + i, $"RNR_{name}", "Renown and reputation", text, buttons));
    withJarl.Add(Menu(0x840 + i, $"RNR_{name}Jarl", "Renown and reputation", text, buttons.Prepend("Throw a festival").ToArray()));
}

FormKey questKey = Own(0x800), effectKey = Own(0x801), spellKey = Own(0x802);
var script = new ScriptEntry { Name = "RNR_RenownQuest" };
script.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", Vanilla(0x14)), Obj("Gold001", Vanilla(0xF)), Obj("RenownPower", spellKey),
    Obj("JarlFaction", Vanilla(0x050920)), // JobJarlFaction
    List("HoldFactions", new uint[]
    {
        0x0267EA, 0x02816C, 0x029DB0, 0x02816B, 0x028170, 0x0267E3, 0x02816E, 0x02816D, 0x02816F,
    }.Select(Vanilla)),
    List("PricePerks", perks), List("RankMenus", alone), List("RankJarlMenus", withJarl),
    Obj("HelpMenu", Menu(0x850, "RNR_Help", "How this works",
        "Renown is how well known you are, from 1 to 1000. Levels give 10, quests 5, dragon souls 5, cleared dungeons 3 and small tasks 1. Every 100 renown makes prices 5 percent better.\n\n" +
        "Reputation is what people think of you, from -1000 (evil) to 1000 (saint). Quests give 10 and small tasks 2. Each murder costs 50. Killing enemies doesn't count. Guards greet you by reputation, and bounty hunters come for anyone evil.\n\n" +
        "Stand next to a jarl to throw a festival for renown. Spend renown or good reputation to clear a bounty.", "Back")),
    Obj("CountsMenu", Menu(0x851, "RNR_Counts", "Deeds counted",
        "These should match General Stats in the game's own menu.\n\nLevel: %.0f\nQuests: %.0f\nSmall tasks: %.0f\nDungeons cleared: %.0f\nDragon souls: %.0f\nMurders: %.0f", "Back")),
    Obj("FestivalMenu", Menu(0x852, "RNR_Festival", "Throw a festival",
        "\"A festival? In your name? For that much gold, my steward will hang the banners himself.\"\n\nCost: %.0f gold\nRenown gained: %.0f\nYour gold: %.0f", "Pay for the festival", "Not now")),
    Obj("FestivalWaitMenu", Menu(0x853, "RNR_FestivalWait", "Throw a festival", "People are still recovering from the last one. You can throw another in %.0f days.", "Back")),
    Obj("FestivalDoneMenu", Menu(0x854, "RNR_FestivalDone", "Throw a festival", "Mead flows, bards play, and your name is on everyone's lips.", "Enjoy it")),
    Obj("NoGoldMenu", Menu(0x855, "RNR_NoGold", "Throw a festival", "You don't have enough gold for that.", "Back")),
    Obj("BountyMenu", Menu(0x856, "RNR_Bounty", "Clear a bounty",
        "Which bounty?\n\nWhiterun: %.0f\nThe Reach: %.0f\nHaafingar: %.0f\nThe Rift: %.0f\nFalkreath: %.0f\nEastmarch: %.0f\nThe Pale: %.0f\nHjaalmarch: %.0f\nWinterhold: %.0f",
        "Whiterun", "The Reach", "Haafingar", "The Rift", "Falkreath", "Eastmarch", "The Pale", "Hjaalmarch", "Winterhold", "Back")),
    Obj("NoBountyMenu", Menu(0x857, "RNR_NoBounty", "Clear a bounty", "You don't have a bounty there.", "Back")),
    Obj("PayMenu", Menu(0x858, "RNR_Pay", "Clear a bounty",
        "Your bounty here is %.0f gold. Clearing it costs %.0f points.\n\nYour renown: %.0f\nYour reputation: %.0f", "Spend renown", "Spend reputation", "Back")),
    Obj("NotEnoughMenu", Menu(0x859, "RNR_NotEnough", "Clear a bounty", "You don't have enough points for that. Only good reputation can be spent.", "Back")),
});
var quest = new Quest(questKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "RNR_RenownQuest", Name = "Renown and Reputation", NextAliasID = 0,
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    VirtualMachineAdapter = new QuestAdapter(),
};
quest.VirtualMachineAdapter.Scripts.Add(script);
mod.Quests.Add(quest);

// Everything but the name comes from LvlBanditMelee1H, which scales with the player.
var hunter = new Npc(Own(0x804), SkyrimRelease.SkyrimSE) { EditorID = "RNR_BountyHunter", Name = "Bounty Hunter" };
hunter.Template.SetTo(Vanilla(0x03DECB));
hunter.Race.SetTo(Vanilla(0x013746));  // NordRace, replaced by the template
hunter.Class.SetTo(Vanilla(0x01326B)); // Citizen, replaced by the template
hunter.Configuration.TemplateFlags =
    NpcConfiguration.TemplateFlag.Traits | NpcConfiguration.TemplateFlag.Stats | NpcConfiguration.TemplateFlag.Factions |
    NpcConfiguration.TemplateFlag.SpellList | NpcConfiguration.TemplateFlag.AIData | NpcConfiguration.TemplateFlag.AIPackages |
    NpcConfiguration.TemplateFlag.ModelAnimation | NpcConfiguration.TemplateFlag.Inventory |
    NpcConfiguration.TemplateFlag.DefPackList | NpcConfiguration.TemplateFlag.AttackData | NpcConfiguration.TemplateFlag.Keywords;
hunter.Configuration.Level = new NpcLevel { Level = 1 };
hunter.Configuration.SpeedMultiplier = 100;
hunter.PlayerSkills = new PlayerSkills { Health = 100, Magicka = 100, Stamina = 100 };
mod.Npcs.Add(hunter);

var worldScript = new ScriptEntry { Name = "RNR_WorldQuest" };
worldScript.Properties.AddRange(new ScriptProperty[]
{
    Obj("PlayerRef", Vanilla(0x14)), Obj("RenownQuest", questKey), Obj("HunterBase", hunter.FormKey),
});
var world = new Quest(Own(0x803), SkyrimRelease.SkyrimSE)
{
    EditorID = "RNR_WorldQuest", Name = "Renown and Reputation World", NextAliasID = 0,
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    VirtualMachineAdapter = new QuestAdapter(),
};
world.VirtualMachineAdapter.Scripts.Add(worldScript);
mod.Quests.Add(world);

var effectScript = new ScriptEntry { Name = "RNR_PowerEffect" };
effectScript.Properties.Add(Obj("RenownQuest", questKey));
var effect = new MagicEffect(effectKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "RNR_PowerEffect", Name = "Renown", Description = "See your renown and reputation.",
    Flags = MagicEffect.Flag.NoDuration | MagicEffect.Flag.NoMagnitude | MagicEffect.Flag.NoArea | MagicEffect.Flag.NoHitEvent,
    Archetype = new MagicEffectArchetype(MagicEffectArchetype.TypeEnum.Script),
    CastType = CastType.FireAndForget, TargetType = TargetType.Self, CastingSoundLevel = SoundLevel.Silent,
    VirtualMachineAdapter = new VirtualMachineAdapter(),
};
effect.VirtualMachineAdapter.Scripts.Add(effectScript);
mod.MagicEffects.Add(effect);
var spell = new Spell(spellKey, SkyrimRelease.SkyrimSE)
{
    EditorID = "RNR_Power", Name = "Renown", Type = SpellType.LesserPower,
    CastType = CastType.FireAndForget, TargetType = TargetType.Self, Flags = SpellDataFlag.ManualCostCalc, BaseCost = 0,
};
spell.EquipmentType.SetTo(Vanilla(0x025BEE));
spell.Effects.Add(new Effect { BaseEffect = effectKey.ToNullableLink<IMagicEffectGetter>(), Data = new EffectData() });
mod.Spells.Add(spell);

// Loads on game versions before 1.6.1130 too
mod.ModHeader.Stats.Version = 1.7f;
mod.BeginWrite.ToPath(args[0]).WithNoLoadOrder().Write();
Console.WriteLine($"Wrote {args[0]}");
