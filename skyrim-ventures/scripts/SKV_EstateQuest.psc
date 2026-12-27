Scriptname SKV_EstateQuest extends Quest
{Skyrim Ventures: buy land, develop it, and collect weekly income.}

; Separate quest, so existing saves start it with clean data.

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto

Message Property LandMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NoIncomeMenu Auto
Message Property BusyMenu Auto
Message Property FullMenu Auto
Message Property ConfirmSellMenu Auto
Message[] Property ForSaleMenus Auto
Message[] Property OwnedMenus Auto
Message[] Property GuardedMenus Auto
Message[] Property TroubleMenus Auto

bool[] Bought
bool[] Guarded
int[] Level
int[] BuildWeeks
int[] TroubleWeeks

float Income = 0.0
float NextWeek = 0.0
bool Ready = false
bool Processing = false

; ---------------------------------------------------------------- tuning

int Function PlotCount()
	return 5
EndFunction

string Function PlotName(int i)
	if i == 0
		return "Plains Farm"
	elseif i == 1
		return "Timber Lot"
	elseif i == 2
		return "Honey Orchard"
	elseif i == 3
		return "Stone Quarry"
	endif
	return "Vineyard"
EndFunction

float Function LandPrice(int i)
	if i == 0
		return 3000.0
	elseif i == 1
		return 4000.0
	elseif i == 2
		return 6000.0
	elseif i == 3
		return 8000.0
	endif
	return 12000.0
EndFunction

; Land gains value over time, whether you own it or not. Only the land does:
; building costs and income stay the same, so building to resell never pays.
SKV_RealtyQuest Function GetRealty()
	return Game.GetFormFromFile(0x809, "SkyrimVentures.esp") as SKV_RealtyQuest
EndFunction

int Function MarketPrice(int i)
	SKV_RealtyQuest realty = GetRealty()
	if !realty
		return LandPrice(i) as int
	endif
	return Math.Floor(LandPrice(i) * realty.GrowthIn(realty.HoldOfPlot(i)))
EndFunction

int Function GrowthPercent(int i)
	SKV_RealtyQuest realty = GetRealty()
	if !realty
		return 0
	endif
	return realty.GrowthPercent(realty.HoldOfPlot(i))
EndFunction

; Cost of going from this level to the next
int Function DevelopCost(int i, int fromLevel)
	if fromLevel == 0
		return (LandPrice(i) * 0.5) as int
	elseif fromLevel == 1
		return (LandPrice(i) * 0.75) as int
	endif
	return LandPrice(i) as int
EndFunction

; Weekly income at a level, before guards
float Function IncomeAt(int i, int atLevel)
	if atLevel <= 0
		return 0.0
	elseif atLevel == 1
		return LandPrice(i) * 0.04
	elseif atLevel == 2
		return LandPrice(i) * 0.09
	endif
	return LandPrice(i) * 0.16
EndFunction

float Function GuardWage(int i)
	return LandPrice(i) * 0.015
EndFunction

int Function RepairCost(int i)
	return (LandPrice(i) * 0.1) as int
EndFunction

float Function RaidChance(int i)
	if Guarded[i]
		return 0.02
	endif
	return 0.08
EndFunction

; Three quarters of what the land is worth now and what was spent on building
int Function SaleValue(int i)
	int spent = MarketPrice(i)
	int paidLevel = Level[i]
	if BuildWeeks[i] > 0
		paidLevel += 1
	endif
	int step = 0
	while step < paidLevel
		spent += DevelopCost(i, step)
		step += 1
	endwhile
	return (spent * 0.75) as int
EndFunction

float Function OwnedValue(int i)
	if !Ready || !Bought[i]
		return 0.0
	endif
	return SaleValue(i)
EndFunction

; ---------------------------------------------------------------- weekly update

Event OnInit()
	Setup()
EndEvent

Function Setup()
	if Ready
		return
	endif
	Ready = true
	Bought = new bool[5]
	Guarded = new bool[5]
	Level = new int[5]
	BuildWeeks = new int[5]
	TroubleWeeks = new int[5]
	NextWeek = Utility.GetCurrentGameTime() + 7.0
	ScheduleNext()
EndFunction

Function ScheduleNext()
	float hours = (NextWeek - Utility.GetCurrentGameTime()) * 24.0
	if hours < 0.1
		hours = 0.1
	endif
	RegisterForSingleUpdateGameTime(hours)
EndFunction

Event OnUpdateGameTime()
	ProcessWeeks()
EndEvent

Function ProcessWeeks()
	if !Ready || Processing
		return
	endif
	Processing = true
	float now = Utility.GetCurrentGameTime()
	float before = Income
	int weeks = 0
	while now >= NextWeek && weeks < 12
		int i = 0
		while i < PlotCount()
			if Bought[i]
				RunPlotWeek(i)
			endif
			i += 1
		endwhile
		NextWeek += 7.0
		weeks += 1
	endwhile
	if now >= NextWeek
		NextWeek = now + 7.0
	endif
	int earned = (Income - before) as int
	if earned > 0
		Debug.Notification("Your land earned " + earned + " gold.")
	endif
	ScheduleNext()
	Processing = false
EndFunction

Function RunPlotWeek(int i)
	; A raided plot earns nothing, pays no guards and stops building
	if TroubleWeeks[i] > 0
		TroubleWeeks[i] = TroubleWeeks[i] - 1
		if TroubleWeeks[i] == 0
			Debug.Notification(PlotName(i) + " is working again.")
		endif
		return
	endif

	if Level[i] > 0
		Income += IncomeAt(i, Level[i]) * Utility.RandomFloat(0.85, 1.15)
		if Guarded[i]
			Income -= GuardWage(i)
		endif
	endif

	if BuildWeeks[i] > 0
		BuildWeeks[i] = BuildWeeks[i] - 1
		if BuildWeeks[i] == 0
			Level[i] = Level[i] + 1
			Debug.Notification(PlotName(i) + " has reached level " + Level[i] + ".")
		endif
	endif

	if Level[i] > 0 && Utility.RandomFloat(0.0, 1.0) < RaidChance(i)
		TroubleWeeks[i] = Utility.RandomInt(2, 4)
		Debug.Notification(PlotName(i) + " has been raided. Check your ledger.")
	endif
EndFunction

; ---------------------------------------------------------------- menus

float Function ExpectedIncome()
	float total = 0.0
	int i = 0
	while i < PlotCount()
		if Bought[i] && TroubleWeeks[i] == 0
			total += PlotIncome(i)
		endif
		i += 1
	endwhile
	return total
EndFunction

float Function PlotIncome(int i)
	float amount = IncomeAt(i, Level[i])
	if Guarded[i] && Level[i] > 0
		amount -= GuardWage(i)
	endif
	return amount
EndFunction

Function OpenEstate()
	Setup()
	ProcessWeeks()
	bool done = false
	while !done
		int choice = LandMenu.Show(Math.Floor(Income), ExpectedIncome(), PlayerRef.GetItemCount(Gold001))
		if choice >= 0 && choice < PlotCount()
			OpenPlot(choice)
		elseif choice == 5
			CollectIncome()
		elseif choice == 6
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
EndFunction

Function CollectIncome()
	int amount = Math.Floor(Income)
	if amount <= 0
		NoIncomeMenu.Show()
		return
	endif
	Income -= amount
	PlayerRef.AddItem(Gold001, amount)
EndFunction

Function OpenPlot(int i)
	; Buying and developing need the hold's jarl or steward. Without them, the
	; menus are ones with no Buy or Develop buttons.
	SKV_PeopleQuest people = Game.GetFormFromFile(0x807, "SkyrimVentures.esp") as SKV_PeopleQuest
	bool canBuy = people && people.LandSellerNear(i)
	Message awayForSale = Game.GetFormFromFile(0x900 + i, "SkyrimVentures.esp") as Message
	Message awayOwned = Game.GetFormFromFile(0x910 + i, "SkyrimVentures.esp") as Message
	Message awayGuarded = Game.GetFormFromFile(0x920 + i, "SkyrimVentures.esp") as Message
	bool done = false
	while !done
		int gold = PlayerRef.GetItemCount(Gold001)
		if !Bought[i]
			Message offer = awayForSale
			if canBuy
				offer = ForSaleMenus[i]
			endif
			int answer = offer.Show(MarketPrice(i), GrowthPercent(i), DevelopCost(i, 0), IncomeAt(i, 1), IncomeAt(i, 3), gold)
			if canBuy && answer == 0
				BuyLand(i)
			else
				done = true
			endif
		elseif TroubleWeeks[i] > 0
			int choice = TroubleMenus[i].Show(Level[i], TroubleWeeks[i], RepairCost(i), SaleValue(i), gold)
			if choice == 0
				Repair(i)
			elseif choice == 1
				SellLand(i)
			else
				done = true
			endif
		else
			Message menu = OwnedMenus[i]
			if canBuy && Guarded[i]
				menu = GuardedMenus[i]
			elseif !canBuy && Guarded[i]
				menu = awayGuarded
			elseif !canBuy
				menu = awayOwned
			endif
			int nextCost = 0
			float nextIncome = 0.0
			if Level[i] < 3 && BuildWeeks[i] == 0
				nextCost = DevelopCost(i, Level[i])
				nextIncome = IncomeAt(i, Level[i] + 1)
			endif
			int choice2 = menu.Show(Level[i], PlotIncome(i), BuildWeeks[i], nextCost, nextIncome, GuardWage(i), GrowthPercent(i), SaleValue(i), gold)
			if !canBuy
				choice2 += 1
			endif
			if choice2 == 0
				Develop(i)
			elseif choice2 == 1
				Guarded[i] = !Guarded[i]
			elseif choice2 == 2
				SellLand(i)
			else
				done = true
			endif
		endif
	endwhile
EndFunction

bool Function Pay(int cost)
	if PlayerRef.GetItemCount(Gold001) < cost
		NoGoldMenu.Show()
		return false
	endif
	PlayerRef.RemoveItem(Gold001, cost)
	return true
EndFunction

Function BuyLand(int i)
	if Pay(MarketPrice(i))
		Bought[i] = true
	endif
EndFunction

Function Develop(int i)
	if Level[i] >= 3
		FullMenu.Show()
		return
	endif
	if BuildWeeks[i] > 0
		BusyMenu.Show()
		return
	endif
	if Pay(DevelopCost(i, Level[i]))
		; One week for the first level, two for the second, three for the third
		BuildWeeks[i] = Level[i] + 1
	endif
EndFunction

Function Repair(int i)
	if Pay(RepairCost(i))
		TroubleWeeks[i] = 0
	endif
EndFunction

Function SellLand(int i)
	int value = SaleValue(i)
	if ConfirmSellMenu.Show(value) != 0
		return
	endif
	Bought[i] = false
	Guarded[i] = false
	Level[i] = 0
	BuildWeeks[i] = 0
	TroubleWeeks[i] = 0
	PlayerRef.AddItem(Gold001, value)
EndFunction
