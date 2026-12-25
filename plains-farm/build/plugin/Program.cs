// Generates the starter PlainsFarm.esp. Usage: dotnet run -- <output path>
// The level markers are placed and assigned in the Creation Kit.
using Mutagen.Bethesda;
using Mutagen.Bethesda.Plugins;
using Mutagen.Bethesda.Skyrim;

var modKey = ModKey.FromNameAndExtension("PlainsFarm.esp");
var mod = new SkyrimMod(modKey, SkyrimRelease.SkyrimSE);
var player = new FormKey(ModKey.FromNameAndExtension("Skyrim.esm"), 0x14);

var script = new ScriptEntry { Name = "PLF_FarmQuest" };
script.Properties.Add(new ScriptObjectProperty
{
    Name = "PlayerRef", Flags = ScriptProperty.Flag.Edited, Object = player.ToLink<ISkyrimMajorRecordGetter>(), Alias = -1,
});
var quest = new Quest(new FormKey(modKey, 0x800), SkyrimRelease.SkyrimSE)
{
    EditorID = "PLF_FarmQuest",
    Name = "Plains Farm",
    Flags = Quest.Flag.StartGameEnabled | Quest.Flag.RunOnce,
    NextAliasID = 0,
    VirtualMachineAdapter = new QuestAdapter(),
};
quest.VirtualMachineAdapter.Scripts.Add(script);
mod.Quests.Add(quest);
mod.ModHeader.Stats.Version = 1.7f;
mod.BeginWrite.ToPath(args[0]).WithNoLoadOrder().Write();
Console.WriteLine($"Wrote {args[0]}");
