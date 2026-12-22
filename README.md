# JediSleep

Aplicativo desktop em português para programar a suspensão e o despertar do computador no Linux. Você escolhe os horários, confere a prévia e autoriza a ação. Depois disso, pode fechar a janela.

[Baixar o AppImage para Linux x86_64](https://github.com/sauliiin/JediSleep/releases/latest/download/JediSleep-x86_64.AppImage)

## No dia a dia

- **Deixe um download rodar por mais 30 minutos.** Use o atalho de 30 min para suspender o PC depois desse intervalo.
- **Programe o computador para a manhã seguinte.** Combine a suspensão às 23h55 com o despertar às 7h15. A prévia mostra em que dia cada ação acontece.
- **Programe só o despertar.** Desative a suspensão no app se preferir suspender o computador manualmente. Para cancelar um plano ativo, basta reabrir o JediSleep.

| Contagem regressiva de 30 min | Suspensão às 23h55 e despertar às 7h15 |
| --- | --- |
| ![Tela de prévia com o contador em 30 minutos e o despertar desativado](previa.png) | ![Tela com agendamento ativo, despertar para amanhã e botão de cancelamento](docs/imagens/agendamento-ativo.png) |

## Como rodar

Após baixar, abra o AppImage com estes comandos no diretório do download.

```sh
chmod +x JediSleep-x86_64.AppImage
./JediSleep-x86_64.AppImage
```

O pacote foi compilado no CachyOS para Linux x86_64 e requer glibc 2.44 ou superior, systemd 254 ou superior, `flock` e X11 ou XWayland. O agendamento usa autorização gráfica via sudo com KDialog ou Zenity, ou via Polkit. O despertar depende de suporte do hardware e do firmware a alarmes durante a suspensão.

## Por dentro do projeto

A interface em Python e CustomTkinter cuida da prévia e da validação dos horários. Scripts shell criam timers transitórios no systemd, que mantêm o plano ativo após fechar a interface. Quando há dois eventos, o despertar é armado primeiro e a suspensão só é programada se ele for confirmado.

O empacotamento em AppImage usa PyInstaller. A suíte de testes cobre o cálculo dos horários, a virada de dia e a validação dos agendamentos.

**Saulo Hugo Rossi** · [@sauliiin](https://github.com/sauliiin)
