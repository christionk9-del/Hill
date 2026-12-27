Scriptname SKV_RealtyQuest extends Quest
{Skyrim Ventures: property values in all nine holds, and houses to rent out.}

; Holds: 0 = Whiterun, 1 = the Reach, 2 = Haafingar, 3 = the Rift, 4 = Falkreath,
; 5 = Eastmarch, 6 = the Pale, 7 = Hjaalmarch, 8 = Winterhold

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
Faction Property JarlFaction Auto
Faction Property StewardFaction Auto
Faction[] Property HoldFactions Auto
; Two for each hold, repeated where there is only one
ActorBase[] Property Stewards Auto

Message Property HomeMenu Auto
Message Property MoreMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NoRentMenu Auto
Message Property ConfirmSellMenu Auto
; One page for each hold
Message[] Property ForSaleMenus Auto
Message[] Property AwayMenus Auto
Message[] Property OwnedMenus Auto

; 1.0 is the starting value. This covers farmland as well as houses.
float[] Growth
bool[] Bought
int[] Paid
int[] EmptyWeeks
bool[] SellerHere

float Rent = 0.0
float NextWeek = 0.0
bool Ready = false
bool Processing = false

; ---------------------------------------------------------------- tuning

int Function HoldCount()
	return 9
EndFunction

string Function HouseName(int hold)
	if hold == 0
		return "Plains District house"
	elseif hold == 1
		return "Markarth stone flats"
	elseif hold == 2
		return "Solitude townhouse"
	elseif hold == 3
		return "Riften canal lodgings"
	elseif hold == 4
		return "Falkreath cottage"
	elseif hold == 5
		return "Windhelm row house"
	elseif hold == 6
		return "Dawnstar boarding house"
	elseif hold == 7
		return "Morthal lake cabin"
	endif
	return "Winterhold lodge"
EndFunction

float Function BasePrice(int hold)
	if hold == 0
		return 8000.0
	elseif hold == 1
		return 7000.0
	elseif hold == 2
		return 15000.0
	elseif hold == 3
		return 6000.0
	elseif hold == 4
		return 4000.0
	elseif hold == 5
		return 5000.0
	elseif hold == 6
		return 4500.0
	elseif hold == 7
		return 2500.0
	endif
	return 3000.0
EndFunction

; About 1 percent a week, though some weeks dip
float Function WeeklyGrowth()
	return Utility.RandomFloat(0.99, 1.03)
EndFunction

float Function MaxGrowth()
	return 4.0
EndFunction

float Function RentRate()
	return 0.03
EndFunction

float Function MoveOutChance()
	return 0.08
EndFunction

; Share of the value you get when selling
float Function SaleShare()
	return 0.9
EndFunction

; ---------------------------------------------------------------- values

float Function GrowthIn(int hold)
	if !Ready
		return 1.0
	endif
	return Growth[hold]
EndFunction

int Function GrowthPercent(int hold)
	return Math.Floor((GrowthIn(hold) - 1.0) * 100.0 + 0.5)
EndFunction

; Plots: Plains Farm, Timber Lot, Honey Orchard, Stone Quarry, Vineyard
int Function HoldOfPlot(int plot)
	if plot <= 1
		return 0
	elseif plot == 2
		return 3
	elseif plot == 3
		return 1
	endif
	return 2
EndFunction

int Function Value(int hold)
	return Math.Floor(BasePrice(hold) * GrowthIn(hold))
EndFunction

int Function WeeklyRent(int hold)
	return Math.Floor(Value(hold) * RentRate())
EndFunction

int Function SaleValue(int hold)
	return Math.Floor(Value(hold) * SaleShare())
EndFunction

float Function OwnedValue(int hold)
	if !Ready || !Bought[hold]
		return 0.0
	endif
	return SaleValue(hold)
EndFunction

; ---------------------------------------------------------------- weekly update

Event OnInit()
	Setup()
EndEvent

Function Setup()
	if Ready
		return
	endif
	Growth = new float[9]
	Bought = new bool[9]
	Paid = new int[9]
	EmptyWeeks = new int[9]
	int hold = 0
	while hold < HoldCount()
		Growth[hold] = 1.0
		hold += 1
	endwhile
	Ready = true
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
	float before = Rent
	int weeks = 0
	while now >= NextWeek && weeks < 12
		int hold = 0
		while hold < HoldCount()
			RunHoldWeek(hold)
			hold += 1
		endwhile
		NextWeek += 7.0
		weeks += 1
	endwhile
	if now >= NextWeek
		NextWeek = now + 7.0
	endif
	int earned = (Rent - before) as int
	if earned > 0
		Debug.Notification("Your tenants paid " + earned + " gold in rent.")
	endif
	ScheduleNext()
	Processing = false
EndFunction

Function RunHoldWeek(int hold)
	; Values move whether you own anything there or not
	float next = Growth[hold] * WeeklyGrowth()
	if next < 1.0
		next = 1.0
	elseif next > MaxGrowth()
		next = MaxGrowth()
	endif
	Growth[hold] = next

	if !Bought[hold]
		return
	endif
	if EmptyWeeks[hold] > 0
		EmptyWeeks[hold] = EmptyWeeks[hold] - 1
		if EmptyWeeks[hold] == 0
			Debug.Notification("New tenants have moved in: " + HouseName(hold) + ".")
		endif
		return
	endif
	Rent += WeeklyRent(hold)
	if Utility.RandomFloat(0.0, 1.0) < MoveOutChance()
		EmptyWeeks[hold] = Utility.RandomInt(1, 2)
		Debug.Notification("Your tenants have moved out: " + HouseName(hold) + ".")
	endif
EndFunction

; ---------------------------------------------------------------- who is here

; The game can only return a random nearby actor, so ask enough times
Function Look()
	SellerHere = new bool[9]
	Actor last = None
	int tries = 0
	while tries < 30
		Actor who = Game.FindRandomActorFromRef(PlayerRef, 300.0)
		if who && who != last && who != PlayerRef
			Meet(who)
			last = who
		endif
		tries += 1
	endwhile
EndFunction

Function Meet(Actor who)
	if who.IsDead() || who.IsHostileToActor(PlayerRef)
		return
	endif
	int i = Stewards.Find(who.GetActorBase())
	if i >= 0
		SellerHere[i / 2] = true
	elseif who.IsInFaction(JarlFaction) || who.IsInFaction(StewardFaction)
		int hold = HoldFactions.Find(who.GetCrimeFaction())
		if hold >= 0
			SellerHere[hold] = true
		endif
	endif
EndFunction

; ---------------------------------------------------------------- menus

Function OpenRealty()
	Setup()
	ProcessWeeks()
	Look()
	bool done = false
	while !done
		float expected = 0.0
		float worth = 0.0
		int hold = 0
		while hold < HoldCount()
			if Bought[hold]
				worth += SaleValue(hold)
				if EmptyWeeks[hold] == 0
					expected += WeeklyRent(hold)
				endif
			endif
			hold += 1
		endwhile
		int choice = HomeMenu.Show(Math.Floor(Rent), expected, worth, PlayerRef.GetItemCount(Gold001))
		if choice >= 0 && choice < 5
			OpenHouse(choice)
		elseif choice == 5
			choice = MoreMenu.Show()
			if choice >= 0 && choice < 4
				OpenHouse(choice + 5)
			endif
		elseif choice == 6
			CollectRent()
		elseif choice == 7
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
EndFunction

Function CollectRent()
	int amount = Math.Floor(Rent)
	if amount <= 0
		NoRentMenu.Show()
		return
	endif
	Rent -= amount
	PlayerRef.AddItem(Gold001, amount)
EndFunction

Function OpenHouse(int hold)
	bool done = false
	while !done
		int gold = PlayerRef.GetItemCount(Gold001)
		if Bought[hold]
			int choice = OwnedMenus[hold].Show(Paid[hold], Value(hold), GrowthPercent(hold), WeeklyRent(hold), EmptyWeeks[hold], SaleValue(hold), gold)
			if choice == 0
				SellHouse(hold)
			else
				done = true
			endif
		else
			Message offer = AwayMenus[hold]
			if SellerHere[hold]
				offer = ForSaleMenus[hold]
			endif
			int answer = offer.Show(Value(hold), GrowthPercent(hold), WeeklyRent(hold), gold)
			if SellerHere[hold] && answer == 0
				BuyHouse(hold)
			else
				done = true
			endif
		endif
	endwhile
EndFunction

Function BuyHouse(int hold)
	int price = Value(hold)
	if PlayerRef.GetItemCount(Gold001) < price
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, price)
	Bought[hold] = true
	Paid[hold] = price
	EmptyWeeks[hold] = 0
EndFunction

Function SellHouse(int hold)
	int price = SaleValue(hold)
	if ConfirmSellMenu.Show(price) != 0
		return
	endif
	Bought[hold] = false
	Paid[hold] = 0
	EmptyWeeks[hold] = 0
	PlayerRef.AddItem(Gold001, price)
EndFunction
