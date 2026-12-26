Scriptname SKV_BankQuest extends Quest
{Skyrim Ventures: savings, loans and debt collectors.}

; This is a separate quest from the ledger so that it starts with clean data
; when an existing save updates from version 1.

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto
SKV_LedgerQuest Property LedgerQuest Auto
ActorBase Property CollectorBase Auto

Message Property BankMenu Auto
Message Property LoanMenu Auto
Message Property OverdueMenu Auto
Message Property DepositMenu Auto
Message Property WithdrawMenu Auto
Message Property BorrowMenu Auto
Message Property RepayMenu Auto
Message Property HelpMenu Auto
Message Property CollectorMenu Auto
Message Property NoGoldMenu Auto
Message Property NoSavingsMenu Auto
Message Property NoSharesMenu Auto

float Savings = 0.0
float Debt = 0.0
float Principal = 0.0
float DueDate = 0.0
float NextWeek = 0.0
int Refusals = 0
bool CollectorsDue = false
bool Ready = false
bool Processing = false
bool Visiting = false
Actor[] Collectors

; ---------------------------------------------------------------- tuning

float Function SavingsRate()
	return 0.01
EndFunction

float Function MaxWeeklyInterest()
	return 200.0
EndFunction

float Function LoanFee()
	return 0.05
EndFunction

float Function LoanRate()
	return 0.06
EndFunction

; Debt stops growing at this multiple of the amount borrowed
float Function DebtCap()
	return 2.0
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
	Collectors = new Actor[4]
	NextWeek = Utility.GetCurrentGameTime() + 7.0
	ScheduleNext()
EndFunction

Function ScheduleNext()
	float hours = (NextWeek - Utility.GetCurrentGameTime()) * 24.0
	if CollectorsDue && hours > 1.0
		; Collectors are waiting for a good moment: look again in an hour
		hours = 1.0
	endif
	if hours < 0.1
		hours = 0.1
	endif
	RegisterForSingleUpdateGameTime(hours)
EndFunction

Event OnUpdateGameTime()
	ProcessWeeks()
	if CollectorsDue
		TryVisit()
		ScheduleNext()
	endif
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
	if weeks > 0
		CleanUpCollectors()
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

	if Debt <= 0.0
		return
	endif
	Debt += Debt * LoanRate()
	if Debt > Principal * DebtCap()
		Debt = Principal * DebtCap()
	endif

	; Half a day of slack absorbs rounding in the game's clock
	if NextWeek >= DueDate - 0.5
		TakeSavings()
		if Debt > 0.0
			CollectorsDue = true
			Debug.Notification("Your loan is overdue. Collectors are looking for you.")
		endif
	elseif NextWeek >= DueDate - 7.5
		Debug.Notification("Your loan is due in one week.")
	endif
EndFunction

; An overdue loan is taken out of savings before anyone is sent
Function TakeSavings()
	int amount = Math.Floor(Savings)
	if amount > DebtOwed()
		amount = DebtOwed()
	endif
	if amount > 0
		Savings -= amount
		ReduceDebt(amount)
		Debug.Notification("Your lender took " + amount + " gold from your savings.")
	endif
	SKV_CourtQuest court = Game.GetFormFromFile(0x808, "SkyrimVentures.esp") as SKV_CourtQuest
	if court && Debt > 0.0
		amount = court.Seize(DebtOwed())
		if amount > 0
			ReduceDebt(amount)
			Debug.Notification("Your lender took " + amount + " gold from your court savings.")
		endif
	endif
EndFunction

; ---------------------------------------------------------------- numbers

int Function DebtOwed()
	return Math.Ceiling(Debt)
EndFunction

Function ReduceDebt(int amount)
	Debt -= amount
	if Debt < 0.01
		Debt = 0.0
		Principal = 0.0
		DueDate = 0.0
		Refusals = 0
		CollectorsDue = false
		Debug.Notification("Your loan is paid off.")
	endif
EndFunction

; ---------------------------------------------------------------- menus

; The front page is in SKV_CourtQuest. These let it use this quest's numbers.

Function CatchUp()
	Setup()
	ProcessWeeks()
EndFunction

int Function SavingsBalance()
	return Math.Floor(Savings)
EndFunction

; Whole days until the loan is due, or 0 if it is overdue
int Function DaysLeft()
	int days = Math.Ceiling(DueDate - Utility.GetCurrentGameTime() - 0.01)
	if days < 0
		return 0
	endif
	return days
EndFunction

; Removes a fraction of the savings and returns how much was lost
int Function LoseSavings(float fraction)
	int amount = Math.Floor(Savings * fraction)
	Savings -= amount
	return amount
EndFunction

; Turns a menu button into an amount no larger than the limit
int Function PickAmount(int choice, int limit)
	int amount = 0
	if choice == 0
		amount = 100
	elseif choice == 1
		amount = 1000
	elseif choice == 2
		amount = 10000
	elseif choice == 3
		amount = limit
	endif
	if amount > limit
		amount = limit
	endif
	return amount
EndFunction

Function Deposit()
	int gold = PlayerRef.GetItemCount(Gold001)
	int choice = DepositMenu.Show(gold, Math.Floor(Savings))
	if choice < 0 || choice > 3
		return
	endif
	int amount = PickAmount(choice, gold)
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
	int amount = PickAmount(choice, available)
	if amount <= 0
		NoSavingsMenu.Show()
		return
	endif
	Savings -= amount
	PlayerRef.AddItem(Gold001, amount)
EndFunction

Function Borrow()
	int choice = BorrowMenu.Show()
	int amount = 0
	if choice == 0
		amount = 1000
	elseif choice == 1
		amount = 5000
	elseif choice == 2
		amount = 10000
	endif
	if amount == 0 || Debt > 0.0
		return
	endif
	Principal = amount
	Debt = amount * (1.0 + LoanFee())
	; Lines up with the weekly update, so this is four to five weeks away
	DueDate = NextWeek + 28.0
	Refusals = 0
	PlayerRef.AddItem(Gold001, amount)
EndFunction

Function Repay()
	int limit = PlayerRef.GetItemCount(Gold001)
	int choice = RepayMenu.Show(DebtOwed(), limit)
	if choice < 0 || choice > 3
		return
	endif
	if limit > DebtOwed()
		limit = DebtOwed()
	endif
	PayGold(PickAmount(choice, limit))
EndFunction

Function PayGold(int amount)
	if amount <= 0 || PlayerRef.GetItemCount(Gold001) < amount
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, amount)
	ReduceDebt(amount)
EndFunction

; ---------------------------------------------------------------- collectors

bool Function GoodMoment()
	if LedgerQuest.IsMenuOpen() || !Game.IsMovementControlsEnabled()
		return false
	endif
	if PlayerRef.IsInCombat() || PlayerRef.IsOnMount()
		return false
	endif
	Cell where = PlayerRef.GetParentCell()
	return where && !where.IsInterior()
EndFunction

Function TryVisit()
	if Visiting
		return
	endif
	Visiting = true
	; Real-time waits only finish once menus are closed, sleeping and waiting included
	Utility.Wait(3.0)
	if CollectorsDue && Debt > 0.0 && GoodMoment()
		CollectorsDue = false
		Visit()
	endif
	Visiting = false
EndFunction

Function Visit()
	; They leave once at least half of what was owed has been cleared
	float target = Debt / 2.0
	bool refused = false
	while Debt > target && !refused
		int choice = CollectorMenu.Show(DebtOwed(), PlayerRef.GetItemCount(Gold001), LedgerQuest.PortfolioValue())
		if choice == 0
			PayGold(DebtOwed())
		elseif choice == 1
			PayGold(Math.Ceiling(Debt - target))
		elseif choice == 2
			HandOverShares()
		else
			refused = true
		endif
	endwhile
	if refused
		Attack()
	endif
EndFunction

Function HandOverShares()
	int value = LedgerQuest.SeizeShares(DebtOwed())
	if value <= 0
		NoSharesMenu.Show()
		return
	endif
	int change = value - DebtOwed()
	if change > 0
		PlayerRef.AddItem(Gold001, change)
		value -= change
	endif
	ReduceDebt(value)
EndFunction

Function Attack()
	int count = 2 + Refusals
	if count > Collectors.Length
		count = Collectors.Length
	endif
	Refusals += 1
	float angle = PlayerRef.GetAngleZ()
	float backX = Math.Sin(angle) * -500.0
	float backY = Math.Cos(angle) * -500.0
	int i = 0
	while i < count
		if Collectors[i] == None
			Actor thug = PlayerRef.PlaceActorAtMe(CollectorBase)
			if thug
				thug.MoveTo(PlayerRef, backX + i * 90.0, backY + i * 90.0, 50.0)
				thug.StartCombat(PlayerRef)
				Collectors[i] = thug
			endif
		endif
		i += 1
	endwhile
EndFunction

; Removes collectors from earlier visits, dead or alive, once out of sight
Function CleanUpCollectors()
	int i = 0
	while i < Collectors.Length
		Actor thug = Collectors[i]
		if thug
			if !thug.Is3DLoaded()
				thug.Disable()
				thug.Delete()
				Collectors[i] = None
			endif
		endif
		i += 1
	endwhile
EndFunction
