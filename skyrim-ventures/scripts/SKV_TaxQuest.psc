Scriptname SKV_TaxQuest extends Quest
{Skyrim Ventures: jarls tax what you own in their hold, and put a bounty on you if you don't pay.}

; Holds: 0 = Whiterun, 1 = the Reach, 2 = Haafingar, 3 = the Rift

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
SKV_LedgerQuest Property LedgerQuest Auto
SKV_EstateQuest Property EstateQuest Auto
Faction[] Property CrimeFactions Auto

Message Property ClearMenu Auto
Message Property DueMenu Auto
Message Property OverdueMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NothingDueMenu Auto

int[] Owed
; Weekly updates left before a hold's jarl acts
int[] Grace
int WeeksToBill = 4
float NextWeek = 0.0
bool Ready = false
bool Processing = false

; ---------------------------------------------------------------- tuning

int Function HoldCount()
	return 4
EndFunction

string Function HoldName(int hold)
	if hold == 0
		return "Whiterun"
	elseif hold == 1
		return "the Reach"
	elseif hold == 2
		return "Haafingar"
	endif
	return "the Rift"
EndFunction

; Share of your holdings' value billed every four weeks
float Function TaxRate()
	return 0.025
EndFunction

; A quarter of the unpaid tax, from 40 up to 500 gold, every week it is overdue
int Function BountyFor(int amount)
	int bounty = amount / 4
	if bounty < 40
		bounty = 40
	elseif bounty > 500
		bounty = 500
	endif
	return bounty
EndFunction

; Jarls stop adding to a bounty that has reached this much
int Function BountyLimit()
	return 2000
EndFunction

float Function HoldingsValue(int hold)
	; Both quests number these four holds the same way
	float value = 0.0
	SKV_RealtyQuest realty = Game.GetFormFromFile(0x809, "SkyrimVentures.esp") as SKV_RealtyQuest
	if realty
		value = realty.OwnedValue(hold)
	endif
	if hold == 0
		return value + LedgerQuest.OwnedValue(0) + LedgerQuest.OwnedValue(1) + LedgerQuest.OwnedValue(2) + EstateQuest.OwnedValue(0) + EstateQuest.OwnedValue(1)
	elseif hold == 1
		return value + LedgerQuest.OwnedValue(3) + EstateQuest.OwnedValue(3)
	elseif hold == 2
		return value + LedgerQuest.OwnedValue(4) + EstateQuest.OwnedValue(4)
	endif
	return value + EstateQuest.OwnedValue(2)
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
	Owed = new int[4]
	Grace = new int[4]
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
	int weeks = 0
	while now >= NextWeek && weeks < 12
		RunWeek()
		NextWeek += 7.0
		weeks += 1
	endwhile
	if now >= NextWeek
		NextWeek = now + 7.0
	endif
	ScheduleNext()
	Processing = false
EndFunction

Function RunWeek()
	int hold = 0
	while hold < HoldCount()
		if Owed[hold] > 0
			if Grace[hold] > 0
				Grace[hold] = Grace[hold] - 1
			endif
			if Grace[hold] == 0
				AddBounty(hold)
			else
				Debug.Notification("Your taxes in " + HoldName(hold) + " are due in one week.")
			endif
		endif
		hold += 1
	endwhile

	WeeksToBill -= 1
	if WeeksToBill <= 0
		WeeksToBill = 4
		SendBills()
	endif
EndFunction

Function SendBills()
	int total = 0
	int hold = 0
	while hold < HoldCount()
		int bill = Math.Floor(HoldingsValue(hold) * TaxRate())
		if bill > 0
			if Owed[hold] == 0
				Grace[hold] = 2
			endif
			Owed[hold] = Owed[hold] + bill
			total += bill
		endif
		hold += 1
	endwhile
	if total > 0
		Debug.Notification("You owe " + total + " gold in new taxes. Check your ledger.")
	endif
EndFunction

Function AddBounty(int hold)
	Faction crime = CrimeFactions[hold]
	if crime.GetCrimeGold() >= BountyLimit()
		return
	endif
	int bounty = BountyFor(Owed[hold])
	crime.ModCrimeGold(bounty)
	Debug.Notification("Unpaid taxes: the jarl of " + HoldName(hold) + " adds " + bounty + " to your bounty.")
EndFunction

; ---------------------------------------------------------------- menus

int Function TotalOwed()
	return Owed[0] + Owed[1] + Owed[2] + Owed[3]
EndFunction

bool Function AnyOverdue()
	int hold = 0
	while hold < HoldCount()
		if Owed[hold] > 0 && Grace[hold] == 0
			return true
		endif
		hold += 1
	endwhile
	return false
EndFunction

; Days until the first jarl acts
int Function DaysLeft()
	int weeks = 2
	int hold = 0
	while hold < HoldCount()
		if Owed[hold] > 0 && Grace[hold] < weeks
			weeks = Grace[hold]
		endif
		hold += 1
	endwhile
	return Math.Ceiling(NextWeek - Utility.GetCurrentGameTime() + (weeks - 1) * 7.0 - 0.01)
EndFunction

int Function DaysToBill()
	return Math.Ceiling(NextWeek - Utility.GetCurrentGameTime() + (WeeksToBill - 1) * 7.0 - 0.01)
EndFunction

Function OpenTaxes()
	Setup()
	ProcessWeeks()
	bool done = false
	while !done
		int gold = PlayerRef.GetItemCount(Gold001)
		int choice
		if TotalOwed() == 0
			float estimate = 0.0
			int hold = 0
			while hold < HoldCount()
				estimate += Math.Floor(HoldingsValue(hold) * TaxRate())
				hold += 1
			endwhile
			choice = ClearMenu.Show(DaysToBill(), estimate, gold)
			if choice == 0
				choice = 5
			else
				choice = 6
			endif
		elseif AnyOverdue()
			choice = OverdueMenu.Show(Owed[0], Owed[1], Owed[2], Owed[3], gold)
		else
			choice = DueMenu.Show(Owed[0], Owed[1], Owed[2], Owed[3], DaysLeft(), gold)
		endif
		if choice == 0
			PayAll()
		elseif choice >= 1 && choice <= 4
			PayHold(choice - 1)
		elseif choice == 5
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
EndFunction

Function PayHold(int hold)
	int amount = Owed[hold]
	if amount <= 0
		NothingDueMenu.Show()
		return
	endif
	if PlayerRef.GetItemCount(Gold001) < amount
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, amount)
	Owed[hold] = 0
	Grace[hold] = 0
EndFunction

Function PayAll()
	if PlayerRef.GetItemCount(Gold001) < TotalOwed()
		NoGoldMenu.Show()
		return
	endif
	int hold = 0
	while hold < HoldCount()
		if Owed[hold] > 0
			PayHold(hold)
		endif
		hold += 1
	endwhile
EndFunction
