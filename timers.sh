# Chamado com sh -eu -c, operação e dois instantes Unix (zero = desativado).
export PATH=/usr/bin:/bin
fail() { echo "$1" >&2; exit 1; }
sleep_at=$2
wake_at=$3
case "$sleep_at$wake_at" in *[!0-9]*) fail "Horário inválido." ;; esac
exec 9>/run/jedisleep.lock
flock -n 9 || fail "Outra alteração está em andamento."

if [ "$1" = cancel ]; then
    # Não cancele um novo plano criado enquanto a senha era solicitada.
    for unit in suspend wake; do
        if systemctl is-active --quiet "jedisleep-$unit.timer"; then
            expected=$sleep_at
            if [ "$unit" = wake ]; then expected=$wake_at; fi
            [ "$(systemctl show -p Description --value "jedisleep-$unit.timer")" = "JediSleep $expected" ] ||
                fail "O agendamento mudou. Confira os horários."
            systemctl stop "jedisleep-$unit.timer"
        fi
    done
    exit 0
fi
[ "$1" = start ] || fail "Operação inválida."
if systemctl is-active --quiet jedisleep-suspend.timer jedisleep-wake.timer; then
    fail "Já existe um agendamento ativo."
fi
now=$(date +%s)
for stamp in "$sleep_at" "$wake_at"; do
    [ "$stamp" -eq 0 ] || [ "$stamp" -gt "$((now+2))" ] ||
        fail "O horário passou durante a autorização. Escolha outro."
done

timer() {
    name=$1
    stamp=$2
    shift 2
    systemd-run --quiet --collect --expand-environment=no --unit="jedisleep-$name" \
        --description="JediSleep $stamp" --on-calendar="@$stamp" \
        --timer-property=AccuracySec=1s --timer-property=RemainAfterElapse=no "$@"
}

# Arme primeiro o despertar. Se ele falhar, nunca solicite a suspensão.
if [ "$wake_at" -ne 0 ]; then
    [ "$sleep_at" -eq 0 ] || [ "$wake_at" -ge "$((sleep_at+60))" ] ||
        fail "Despertar muito próximo da suspensão."
    timer wake "$wake_at" --timer-property=WakeSystem=yes /usr/bin/true
fi
if [ "$sleep_at" -ne 0 ]; then
    # Se o PC dormiu antes do horário, não o suspenda de novo ao retomar.
    if ! timer suspend "$sleep_at" /usr/bin/sh -eu -c '
        [ "$(/usr/bin/date +%s)" -le "$(($1+15))" ] || exit 0
        if [ "$2" -ne 0 ]; then
            [ "$(/usr/bin/systemctl show -p Description --value jedisleep-wake.timer)" = "JediSleep $2" ]
            /usr/bin/systemctl is-active --quiet jedisleep-wake.timer
        fi
        exec /usr/bin/systemctl suspend
    ' JediSleep "$sleep_at" "$wake_at"; then
        if [ "$wake_at" -ne 0 ]; then systemctl stop jedisleep-wake.timer; fi
        fail "Falha ao agendar a suspensão."
    fi
fi
