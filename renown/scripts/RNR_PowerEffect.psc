Scriptname RNR_PowerEffect extends ActiveMagicEffect
{Opens the renown page when the lesser power is used.}

RNR_RenownQuest Property RenownQuest Auto

Event OnEffectStart(Actor akTarget, Actor akCaster)
	RenownQuest.RequestOpen()
EndEvent
