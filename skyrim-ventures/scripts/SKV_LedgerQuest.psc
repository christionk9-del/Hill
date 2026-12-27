Scriptname SKV_LedgerQuest extends Quest
{Skyrim Ventures: share prices, weekly dividends, random events and the ledger menu.}

; Tuning numbers live in functions, not properties. Properties are baked into
; the save, so a later update could never rebalance an existing playthrough.

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
Spell Property LedgerPower Auto

Message Property MainMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NoSharesMenu Auto
Message Property SoldOutMenu Auto
Message[] Property NormalMenus Auto
Message[] Property BoomMenus Auto
Message[] Property TroubleMenus Auto

; Status values: 0 = normal, 1 = boom, 2 = trouble
float[] Price
int[] Owned
int[] Status
int[] WeeksLeft

float Dividends = 0.0
float NextPayday = 0.0
bool Ready = false
bool OpenRequested = false
bool MenuOpen = false
bool Processing = false

; ---------------------------------------------------------------- tuning

int Function BusinessCount()
	return 5
EndFunction

int Function MaxShares()
	return 20
EndFunction

float Function SellRate()
	return 0.9
EndFunction

string Function BusinessName(int i)
	if i == 0
		return "The Bannered Mare"
	elseif i == 1
		return "Riverwood Trader"
	elseif i == 2
		return "Warmaiden's"
	elseif i == 3
		return "Left Hand Mine"
	endif
	return "East Empire Company"
EndFunction

float Function BasePrice(int i)
	if i == 0
		return 250.0
	elseif i == 1
		return 400.0
	elseif i == 2
		return 600.0
	elseif i == 3
		return 900.0
	endif
	return 1500.0
EndFunction

; Weekly dividend as a fraction of the base price
float Function Yield(int i)
	if i == 0
		return 0.026
	elseif i == 1
		return 0.03
	elseif i == 2
		return 0.035
	elseif i == 3
		return 0.052
	endif
	return 0.065
EndFunction

float Function TroubleChance(int i)
	if i == 0
		return 0.03
	elseif i == 1
		return 0.05
	elseif i == 2
		return 0.06
	elseif i == 3
		return 0.12
	endif
	return 0.14
EndFunction

float Function BoomChance(int i)
	if i == 0
		return 0.05
	elseif i == 1
		return 0.06
	elseif i == 2
		return 0.07
	elseif i == 3
		return 0.08
	endif
	return 0.10
EndFunction

; Largest random weekly price move as a fraction of the base price
float Function Volatility(int i)
	if i == 0
		return 0.05
	elseif i == 1
		return 0.08
	elseif i == 2
		return 0.10
	elseif i == 3
		return 0.15
	endif
	return 0.20
EndFunction

; Share price multiplier when trouble strikes
float Function TroubleDrop(int i)
	if i == 0
		return 0.85
	elseif i == 1
		return 0.8
	elseif i == 2
		return 0.75
	elseif i == 3
		return 0.6
	endif
	return 0.5
EndFunction

float Function RepairCost(int i)
	return BasePrice(i) * 1.5
EndFunction

; ---------------------------------------------------------------- startup

Event OnInit()
	; Start-game-enabled quests can receive OnInit twice; Setup guards for that.
	RegisterForSingleUpdate(3.0)
EndEvent

Event OnUpdate()
	if !Ready
		; Hold off while controls are locked (new-game intro, scripted scenes)
		if !Game.IsMovementControlsEnabled()
			RegisterForSingleUpdate(10.0)
			return
		endif
		Setup()
	endif
	if OpenRequested
		OpenRequested = false
		OpenLedger()
	endif
EndEvent

Function Setup()
	if Ready
		return
	endif
	Ready = true
	Price = new float[5]
	Owned = new int[5]
	Status = new int[5]
	WeeksLeft = new int[5]
	int i = 0
	while i < BusinessCount()
		Price[i] = BasePrice(i)
		i += 1
	endwhile
	NextPayday = Utility.GetCurrentGameTime() + 7.0
	PlayerRef.AddSpell(LedgerPower, true)
	Debug.Notification("Your business ledger is under Powers in the magic menu.")
	ScheduleNextPayday()
EndFunction

; ---------------------------------------------------------------- weekly update

Event OnUpdateGameTime()
	ProcessPaydays()
EndEvent

Function ScheduleNextPayday()
	float hours = (NextPayday - Utility.GetCurrentGameTime()) * 24.0
	if hours < 0.1
		hours = 0.1
	endif
	RegisterForSingleUpdateGameTime(hours)
EndFunction

Function ProcessPaydays()
	if !Ready || Processing
		return
	endif
	Processing = true
	float now = Utility.GetCurrentGameTime()
	float before = Dividends
	int weeks = 0
	while now >= NextPayday && weeks < 12
		RunWeek()
		NextPayday += 7.0
		weeks += 1
	endwhile
	if now >= NextPayday
		; Very long absence (jail, console): drop the backlog instead of looping
		NextPayday = now + 7.0
	endif
	int earned = (Dividends - before) as int
	if earned > 0
		Debug.Notification("Business ledger: " + earned + " gold in dividends.")
	endif
	ScheduleNextPayday()
	Processing = false
EndFunction

Function RunWeek()
	int i = 0
	while i < BusinessCount()
		RunBusinessWeek(i)
		i += 1
	endwhile
EndFunction

Function RunBusinessWeek(int i)
	; Pay out on the status the business had during the week just ended
	if Owned[i] > 0
		Dividends += Owned[i] * DividendPerShare(i) * Utility.RandomFloat(0.8, 1.2)
	endif

	float base = BasePrice(i)
	float value = Price[i]
	value += (base - value) * 0.1
	value += base * Volatility(i) * Utility.RandomFloat(-1.0, 1.0)

	if Status[i] != 0
		WeeksLeft[i] = WeeksLeft[i] - 1
		if WeeksLeft[i] <= 0
			if Status[i] == 2
				Announce(i, "is back in business.")
			endif
			Status[i] = 0
		endif
	else
		float roll = Utility.RandomFloat(0.0, 1.0)
		if roll < TroubleChance(i)
			Status[i] = 2
			WeeksLeft[i] = Utility.RandomInt(2, 4)
			value *= TroubleDrop(i)
			Announce(i, "is in trouble. Check your ledger.")
		elseif roll < TroubleChance(i) + BoomChance(i)
			Status[i] = 1
			WeeksLeft[i] = Utility.RandomInt(1, 3)
			value *= 1.1
			Announce(i, "is booming.")
		endif
	endif

	if value < base * 0.3
		value = base * 0.3
	elseif value > base * 1.6
		value = base * 1.6
	endif
	Price[i] = value
EndFunction

Function Announce(int i, string text)
	if Owned[i] > 0
		Debug.Notification(BusinessName(i) + " " + text)
	endif
EndFunction

; ---------------------------------------------------------------- numbers

float Function DividendPerShare(int i)
	if Status[i] == 2
		return 0.0
	elseif Status[i] == 1
		return BasePrice(i) * Yield(i) * 2.0
	endif
	return BasePrice(i) * Yield(i)
EndFunction

int Function BuyPrice(int i)
	return Math.Ceiling(Price[i])
EndFunction

int Function SellPrice(int i)
	return Math.Floor(Price[i] * SellRate())
EndFunction

float Function OwnedValue(int i)
	if !Ready
		return 0.0
	endif
	return Owned[i] * SellPrice(i)
EndFunction

float Function PortfolioValue()
	float total = 0.0
	int i = 0
	while i < BusinessCount() && Ready
		total += Owned[i] * SellPrice(i)
		i += 1
	endwhile
	return total
EndFunction

; ---------------------------------------------------------------- menus

; Called by the power. The menu runs on the quest's own update so it does not
; depend on a magic effect that has already ended.
Function RequestOpen()
	OpenRequested = true
	RegisterForSingleUpdate(0.1)
EndFunction

Function OpenLedger()
	if MenuOpen
		return
	endif
	MenuOpen = true
	ProcessPaydays()
	; Some deals have to be made in person, so see who is here first
	SKV_PeopleQuest people = GetPeople()
	if people
		people.Look()
	endif
	bool khajiit = people && people.KhajiitNear()
	Message front
	if khajiit
		front = Game.GetFormFromFile(0x815, "SkyrimVentures.esp") as Message
	else
		front = Game.GetFormFromFile(0x816, "SkyrimVentures.esp") as Message
	endif
	Message guide = Game.GetFormFromFile(0x817, "SkyrimVentures.esp") as Message
	bool done = !front
	while !done
		int choice = front.Show(Math.Floor(Dividends), PortfolioValue(), PlayerRef.GetItemCount(Gold001))
		if khajiit
			; This page has the caravan as its first button
			choice -= 1
		endif
		if choice == -1 && khajiit
			OpenCaravan()
		elseif choice == 0
			OpenShares()
		elseif choice == 1
			OpenEstate()
		elseif choice == 2
			OpenRealty()
		elseif choice == 3
			OpenBank()
		elseif choice == 4
			OpenTaxes()
		elseif choice == 5
			guide.Show()
		else
			done = true
		endif
	endwhile
	MenuOpen = false
EndFunction

SKV_PeopleQuest Function GetPeople()
	return Game.GetFormFromFile(0x807, "SkyrimVentures.esp") as SKV_PeopleQuest
EndFunction

Function OpenShares()
	bool done = false
	while !done
		float daysLeft = NextPayday - Utility.GetCurrentGameTime()
		int choice = MainMenu.Show(Math.Floor(Dividends), PortfolioValue(), Math.Ceiling(daysLeft - 0.01), PlayerRef.GetItemCount(Gold001))
		if choice >= 0 && choice < BusinessCount()
			OpenBusiness(choice)
		elseif choice == 5
			CollectDividends()
		elseif choice == 6
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
EndFunction

; These, and the front page, are looked up by ID instead of being properties,
; because a property added in an update may stay empty on saves where this quest is already running.
Function OpenBank()
	SKV_CourtQuest court = Game.GetFormFromFile(0x808, "SkyrimVentures.esp") as SKV_CourtQuest
	if court
		court.OpenBanking()
	endif
EndFunction

Function OpenTaxes()
	SKV_TaxQuest taxes = Game.GetFormFromFile(0x806, "SkyrimVentures.esp") as SKV_TaxQuest
	if taxes
		taxes.OpenTaxes()
	endif
EndFunction

Function OpenCaravan()
	SKV_CaravanQuest caravan = Game.GetFormFromFile(0x805, "SkyrimVentures.esp") as SKV_CaravanQuest
	if caravan
		caravan.OpenCaravan()
	endif
EndFunction

Function OpenRealty()
	SKV_RealtyQuest realty = Game.GetFormFromFile(0x809, "SkyrimVentures.esp") as SKV_RealtyQuest
	if realty
		realty.OpenRealty()
	endif
EndFunction

Function OpenEstate()
	SKV_EstateQuest estate = Game.GetFormFromFile(0x804, "SkyrimVentures.esp") as SKV_EstateQuest
	if estate
		estate.OpenEstate()
	endif
EndFunction

bool Function IsMenuOpen()
	return MenuOpen
EndFunction

; Takes shares worth at least the amount if possible, and returns their value
int Function SeizeShares(int amount)
	int total = 0
	int i = 0
	while i < BusinessCount() && total < amount && Ready
		int each = SellPrice(i)
		int count = (amount - total + each - 1) / each
		if count > Owned[i]
			count = Owned[i]
		endif
		Owned[i] = Owned[i] - count
		total += count * each
		i += 1
	endwhile
	return total
EndFunction

Function CollectDividends()
	int amount = Math.Floor(Dividends)
	if amount > 0
		Dividends -= amount
		PlayerRef.AddItem(Gold001, amount)
	endif
EndFunction

Function OpenBusiness(int i)
	; Without the owner here, the menus are ones with no Buy buttons
	SKV_PeopleQuest people = GetPeople()
	bool canBuy = people && people.OwnerNear(i)
	Message awayNormal = Game.GetFormFromFile(0x8D0 + i, "SkyrimVentures.esp") as Message
	Message awayBoom = Game.GetFormFromFile(0x8E0 + i, "SkyrimVentures.esp") as Message
	bool done = false
	while !done
		int gold = PlayerRef.GetItemCount(Gold001)
		if Status[i] == 2
			int choice = TroubleMenus[i].Show(SellPrice(i), Owned[i], WeeksLeft[i], RepairCost(i), gold)
			if choice == 0
				Repair(i)
			elseif choice == 1
				Sell(i, 1)
			elseif choice == 2
				Sell(i, MaxShares())
			else
				done = true
			endif
		else
			Message menu = NormalMenus[i]
			if canBuy && Status[i] == 1
				menu = BoomMenus[i]
			elseif !canBuy && Status[i] == 1
				menu = awayBoom
			elseif !canBuy
				menu = awayNormal
			endif
			int choice2 = menu.Show(BuyPrice(i), SellPrice(i), DividendPerShare(i), Owned[i], MaxShares(), gold)
			if !canBuy
				choice2 += 2
			endif
			if choice2 == 0
				Buy(i, 1)
			elseif choice2 == 1
				Buy(i, 5)
			elseif choice2 == 2
				Sell(i, 1)
			elseif choice2 == 3
				Sell(i, 5)
			elseif choice2 == 4
				Sell(i, MaxShares())
			else
				done = true
			endif
		endif
	endwhile
EndFunction

; Buys up to the requested number, limited by the share cap and the player's gold
Function Buy(int i, int count)
	int available = MaxShares() - Owned[i]
	if available <= 0
		SoldOutMenu.Show()
		return
	endif
	int cost = BuyPrice(i)
	int affordable = PlayerRef.GetItemCount(Gold001) / cost
	if affordable <= 0
		NoGoldMenu.Show()
		return
	endif
	if count > available
		count = available
	endif
	if count > affordable
		count = affordable
	endif
	PlayerRef.RemoveItem(Gold001, count * cost)
	Owned[i] = Owned[i] + count
EndFunction

Function Sell(int i, int count)
	if count > Owned[i]
		count = Owned[i]
	endif
	if count <= 0
		NoSharesMenu.Show()
		return
	endif
	Owned[i] = Owned[i] - count
	PlayerRef.AddItem(Gold001, count * SellPrice(i))
EndFunction

Function Repair(int i)
	int cost = RepairCost(i) as int
	if PlayerRef.GetItemCount(Gold001) < cost
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, cost)
	Status[i] = 0
	WeeksLeft[i] = 0
EndFunction
