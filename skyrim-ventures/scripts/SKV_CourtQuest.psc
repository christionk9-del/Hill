Scriptname SKV_CourtQuest extends Quest
{Skyrim Ventures: savings held by the jarls' courts, crooked merchants, and the bank's front page.}

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
SKV_BankQuest Property BankQuest Auto
SKV_PeopleQuest Property PeopleQuest Auto

Message Property HomeMenu Auto
Message Property LoanMenu Auto
Message Property OverdueMenu Auto
Message Property DepositMenu Auto
Message Property WithdrawMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NoSavingsMenu Auto
Message Property NeedMerchantMenu Auto
Message Property NeedJarlMenu Auto
Message Property NeedTrustMenu Auto
Message Property NeedLenderMenu Auto

float Savings = 0.0
float NextWeek = 0.0
int WeeksToCheck = 4
bool Ready = false
bool Processing = false

; ---------------------------------------------------------------- tuning

float Function SavingsRate()
	return 0.02
EndFunction

float Function MaxWeeklyInterest()
	return 400.0
EndFunction

; Chance every four weeks that a merchant helps themselves to your savings
float Function CorruptionChance()
	return 0.1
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
	float interest = Savings * SavingsRate()
	if interest > MaxWeeklyInterest()
		interest = MaxWeeklyInterest()
	endif
	Savings += interest

	WeeksToCheck -= 1
	if WeeksToCheck <= 0
		WeeksToCheck = 4
		if BankQuest.SavingsBalance() > 0 && Utility.RandomFloat(0.0, 1.0) < CorruptionChance()
			int lost = BankQuest.LoseSavings(Utility.RandomFloat(0.2, 0.6))
			if lost > 0
				Debug.Notification("A corrupt merchant has skimmed " + lost + " gold from your savings.")
			endif
		endif
	endif
EndFunction

; Used when a loan is overdue. Returns how much was taken.
int Function Seize(int amount)
	int available = Math.Floor(Savings)
	if amount > available
		amount = available
	endif
	Savings -= amount
	return amount
EndFunction

; ---------------------------------------------------------------- menus

Function OpenBanking()
	Setup()
	ProcessWeeks()
	BankQuest.CatchUp()
	bool done = false
	while !done
		int gold = PlayerRef.GetItemCount(Gold001)
		int merchant = BankQuest.SavingsBalance()
		int court = Math.Floor(Savings)
		int owed = BankQuest.DebtOwed()
		int choice
		if owed <= 0
			choice = HomeMenu.Show(merchant, court, gold)
		elseif BankQuest.DaysLeft() > 0
			choice = LoanMenu.Show(merchant, court, owed, BankQuest.DaysLeft(), gold)
		else
			choice = OverdueMenu.Show(merchant, court, owed, gold)
		endif
		if choice == 0
			if PeopleQuest.MerchantNear()
				BankQuest.Deposit()
			else
				NeedMerchantMenu.Show()
			endif
		elseif choice == 1
			if PeopleQuest.TrustedJarlNear()
				Deposit()
			elseif PeopleQuest.JarlNear()
				NeedTrustMenu.Show()
			else
				NeedJarlMenu.Show()
			endif
		elseif choice == 2
			BankQuest.Withdraw()
		elseif choice == 3
			Withdraw()
		elseif choice == 4
			if owed > 0
				BankQuest.Repay()
			elseif PeopleQuest.MerchantNear() || PeopleQuest.TrustedJarlNear()
				BankQuest.Borrow()
			else
				NeedLenderMenu.Show()
			endif
		elseif choice == 5
			HelpMenu.Show()
		else
			done = true
		endif
	endwhile
EndFunction

Function Deposit()
	int gold = PlayerRef.GetItemCount(Gold001)
	int choice = DepositMenu.Show(gold, Math.Floor(Savings))
	if choice < 0 || choice > 3
		return
	endif
	int amount = BankQuest.PickAmount(choice, gold)
	if amount <= 0
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, amount)
	Savings += amount
EndFunction

Function Withdraw()
	int available = Math.Floor(Savings)
	int choice = WithdrawMenu.Show(available)
	if choice < 0 || choice > 3
		return
	endif
	int amount = BankQuest.PickAmount(choice, available)
	if amount <= 0
		NoSavingsMenu.Show()
		return
	endif
	Savings -= amount
	PlayerRef.AddItem(Gold001, amount)
EndFunction
