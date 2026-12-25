Scriptname SKV_LedgerEffect extends ActiveMagicEffect
{Opens the business ledger when the lesser power is used.}

SKV_LedgerQuest Property LedgerQuest Auto

Event OnEffectStart(Actor akTarget, Actor akCaster)
	LedgerQuest.RequestOpen()
EndEvent
