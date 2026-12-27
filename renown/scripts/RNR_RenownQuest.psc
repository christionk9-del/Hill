Scriptname RNR_RenownQuest extends Quest
{Renown (1 to 1000) and reputation (-1000 to 1000), driven by the game's own statistics.}

; Tuning numbers are functions so that updates apply to existing saves.

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
Spell Property RenownPower Auto
Faction Property JarlFaction Auto
; Whiterun, the Reach, Haafingar, the Rift, Falkreath, Eastmarch, the Pale, Hjaalmarch, Winterhold
Faction[] Property HoldFactions Auto
; Price perks for 100, 200 ... 1000 renown
Perk[] Property PricePerks Auto

; One page for each reputation rank, worst first, without and with a jarl near
Message[] Property RankMenus Auto
Message[] Property RankJarlMenus Auto
Message Property HelpMenu Auto
Message Property CountsMenu Auto
Message Property FestivalMenu Auto
Message Property FestivalWaitMenu Auto
Message Property FestivalDoneMenu Auto
Message Property NoGoldMenu Auto
Message Property BountyMenu Auto
Message Property NoBountyMenu Auto
Message Property PayMenu Auto
Message Property NotEnoughMenu Auto

int Renown = 1
int Reputation = 0
int Tier = 0
int SeenLevel = 1
int SeenQuests = 0
int SeenMisc = 0
int SeenDungeons = 0
int SeenDragons = 0
int SeenMurders = 0
float NextFestival = 0.0
bool Ready = false
bool OpenRequested = false
bool MenuOpen = false
bool Counting = false

; ---------------------------------------------------------------- tuning

int Function LevelRenown()
	return 10
EndFunction

int Function QuestRenown()
	return 5
EndFunction

int Function MiscRenown()
	return 1
EndFunction

int Function DungeonRenown()
	return 3
EndFunction

int Function DragonRenown()
	return 5
EndFunction

int Function QuestReputation()
	return 10
EndFunction

int Function MiscReputation()
	return 2
EndFunction

int Function MurderReputation()
	return -50
EndFunction

; Deeds from before the mod was installed can't take you past this
int Function StartingLimit()
	return 500
EndFunction

int Function FestivalCost()
	return 5000
EndFunction

int Function FestivalRenown()
	return 50
EndFunction

float Function FestivalWait()
	return 28.0
EndFunction

; One point clears this much bounty
int Function BountyPerPoint()
	return 20
EndFunction

; ---------------------------------------------------------------- startup

Event OnInit()
	RegisterForSingleUpdate(3.0)
EndEvent

Event OnUpdate()
	if !Ready
		if !Game.IsMovementControlsEnabled()
			RegisterForSingleUpdate(10.0)
			return
		endif
		Setup()
	endif
	if OpenRequested
		OpenRequested = false
		OpenPage()
	endif
EndEvent

Event OnUpdateGameTime()
	CountDeeds()
	RegisterForSingleUpdateGameTime(0.25)
EndEvent

Function Setup()
	if Ready
		return
	endif
	Ready = true
	; Credit for everything done so far, up to a limit
	CountDeeds()
	if Renown > StartingLimit()
		Renown = StartingLimit()
	endif
	if Reputation > StartingLimit()
		Reputation = StartingLimit()
	elseif Reputation < -StartingLimit()
		Reputation = -StartingLimit()
	endif
	UpdatePrices()
	PlayerRef.AddSpell(RenownPower, true)
	Debug.Notification("Your renown is under Powers in the magic menu.")
	RegisterForSingleUpdateGameTime(0.25)
EndFunction

; ---------------------------------------------------------------- deeds

int Function Gained(int now, int seen)
	if now > seen
		return now - seen
	endif
	return 0
EndFunction

Function CountDeeds()
	if !Ready || Counting
		return
	endif
	Counting = true
	int level = PlayerRef.GetLevel()
	int quests = Game.QueryStat("Quests Completed")
	int misc = Game.QueryStat("Misc Objectives Completed")
	int dungeons = Game.QueryStat("Dungeons Cleared")
	int dragons = Game.QueryStat("Dragon Souls Collected")
	int murders = Game.QueryStat("Murders")

	int newQuests = Gained(quests, SeenQuests)
	int newMisc = Gained(misc, SeenMisc)
	int fame = Gained(level, SeenLevel) * LevelRenown() + newQuests * QuestRenown() + newMisc * MiscRenown()
	fame += Gained(dungeons, SeenDungeons) * DungeonRenown() + Gained(dragons, SeenDragons) * DragonRenown()
	int standing = newQuests * QuestReputation() + newMisc * MiscReputation()
	standing += Gained(murders, SeenMurders) * MurderReputation()

	; Always follow the counters, so a legendary skill or level reset can't pay twice
	if level > SeenLevel
		SeenLevel = level
	endif
	SeenQuests = quests
	SeenMisc = misc
	SeenDungeons = dungeons
	SeenDragons = dragons
	SeenMurders = murders

	if fame > 0
		ChangeRenown(fame)
	endif
	if standing != 0
		ChangeReputation(standing)
	endif
	Counting = false
EndFunction

Function ChangeRenown(int amount)
	int before = Renown
	Renown += amount
	if Renown > 1000
		Renown = 1000
	elseif Renown < 1
		Renown = 1
	endif
	if Renown > before
		Debug.Notification("Renown +" + (Renown - before) + " (" + Renown + ")")
	elseif Renown < before
		Debug.Notification("Renown -" + (before - Renown) + " (" + Renown + ")")
	endif
	UpdatePrices()
EndFunction

Function ChangeReputation(int amount)
	int before = Reputation
	int oldRank = Rank()
	Reputation += amount
	if Reputation > 1000
		Reputation = 1000
	elseif Reputation < -1000
		Reputation = -1000
	endif
	if Reputation > before
		Debug.Notification("Reputation +" + (Reputation - before) + " (" + Reputation + ")")
	elseif Reputation < before
		Debug.Notification("Reputation -" + (before - Reputation) + " (" + Reputation + ")")
	endif
	if Rank() != oldRank
		Debug.Notification("People now see you as: " + RankName(Rank()))
	endif
EndFunction

; Keeps exactly one price perk: 5 percent better for every 100 renown
Function UpdatePrices()
	int wanted = Renown / 100
	if wanted == Tier && (wanted == 0 || PlayerRef.HasPerk(PricePerks[wanted - 1]))
		return
	endif
	int i = 0
	while i < PricePerks.Length
		if i != wanted - 1 && PlayerRef.HasPerk(PricePerks[i])
			PlayerRef.RemovePerk(PricePerks[i])
		endif
		i += 1
	endwhile
	if wanted > 0
		PlayerRef.AddPerk(PricePerks[wanted - 1])
	endif
	if wanted > Tier
		Debug.Notification("Merchants now give you " + (wanted * 5) + " percent better prices.")
	endif
	Tier = wanted
EndFunction

; ---------------------------------------------------------------- ranks

int Function Rank()
	if Reputation <= -750
		return 0
	elseif Reputation <= -400
		return 1
	elseif Reputation <= -100
		return 2
	elseif Reputation < 100
		return 3
	elseif Reputation < 400
		return 4
	elseif Reputation < 750
		return 5
	endif
	return 6
EndFunction

string Function RankName(int which)
	if which == 0
		return "Evil"
	elseif which == 1
		return "Villain"
	elseif which == 2
		return "Outlaw"
	elseif which == 3
		return "Neutral"
	elseif which == 4
		return "Respected"
	elseif which == 5
		return "Hero"
	endif
	return "Saint"
EndFunction

; ---------------------------------------------------------------- pages

Function RequestOpen()
	OpenRequested = true
	RegisterForSingleUpdate(0.1)
EndFunction

; The game can only return a random nearby actor, so ask enough times
bool Function JarlNear()
	int tries = 0
	while tries < 30
		Actor who = Game.FindRandomActorFromRef(PlayerRef, 300.0)
		if who && who != PlayerRef
			if who.IsInFaction(JarlFaction) && !who.IsDead() && !who.IsHostileToActor(PlayerRef)
				return true
			endif
		endif
		tries += 1
	endwhile
	return false
EndFunction

int Function TotalBounty()
	int total = 0
	int i = 0
	while i < HoldFactions.Length
		total += Bounty(i)
		i += 1
	endwhile
	return total
EndFunction

int Function Bounty(int hold)
	return HoldFactions[hold].GetCrimeGold()
EndFunction

Function OpenPage()
	if MenuOpen
		return
	endif
	MenuOpen = true
	CountDeeds()
	bool jarl = JarlNear()
	bool done = false
	while !done
		Message page = RankMenus[Rank()]
		if jarl
			page = RankJarlMenus[Rank()]
		endif
		int choice = page.Show(Renown, Tier * 5, Reputation, TotalBounty(), PlayerRef.GetItemCount(Gold001))
		if jarl
			; This page has the festival as its first button
			choice -= 1
		endif
		if choice == -1 && jarl
			Festival()
		elseif choice == 0
			ClearBounty()
		elseif choice == 1
			CountsMenu.Show(SeenLevel, SeenQuests, SeenMisc, SeenDungeons, SeenDragons, SeenMurders)
		elseif choice == 2
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
	MenuOpen = false
EndFunction

Function Festival()
	float now = Utility.GetCurrentGameTime()
	if now < NextFestival
		FestivalWaitMenu.Show(Math.Ceiling(NextFestival - now - 0.01))
		return
	endif
	if FestivalMenu.Show(FestivalCost(), FestivalRenown(), PlayerRef.GetItemCount(Gold001)) != 0
		return
	endif
	if PlayerRef.GetItemCount(Gold001) < FestivalCost()
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, FestivalCost())
	NextFestival = now + FestivalWait()
	ChangeRenown(FestivalRenown())
	FestivalDoneMenu.Show()
EndFunction

Function ClearBounty()
	if TotalBounty() <= 0
		NoBountyMenu.Show()
		return
	endif
	int hold = BountyMenu.Show(Bounty(0), Bounty(1), Bounty(2), Bounty(3), Bounty(4), Bounty(5), Bounty(6), Bounty(7), Bounty(8))
	if hold < 0 || hold >= HoldFactions.Length
		return
	endif
	int amount = Bounty(hold)
	if amount <= 0
		NoBountyMenu.Show()
		return
	endif
	int cost = (amount + BountyPerPoint() - 1) / BountyPerPoint()
	int choice = PayMenu.Show(amount, cost, Renown, Reputation)
	if choice == 0
		; Renown never drops below 1
		if Renown - cost < 1
			NotEnoughMenu.Show()
			return
		endif
		ChangeRenown(-cost)
	elseif choice == 1
		; Only a good name can be spent
		if Reputation < cost
			NotEnoughMenu.Show()
			return
		endif
		ChangeReputation(-cost)
	else
		return
	endif
	HoldFactions[hold].SetCrimeGold(0)
	HoldFactions[hold].SetCrimeGoldViolent(0)
	Debug.Notification("Your bounty has been cleared.")
EndFunction
