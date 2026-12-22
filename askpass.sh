#!/bin/sh
# A resposta vai diretamente ao sudo pelo canal de askpass.
if [ -x /usr/bin/kdialog ]; then
    exec /usr/bin/kdialog --title JediSleep --password "Senha de administrador para alterar o agendamento"
fi
exec /usr/bin/zenity --password --title="JediSleep — Autorizar agendamento"
