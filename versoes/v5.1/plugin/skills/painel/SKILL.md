---
name: painel
description: Abre o painel ao vivo do squad (agentes trabalhando em tempo real, linha do tempo e documentos do projeto). Use quando o usuário pedir /painel ou quiser ver os agentes trabalhando.
argument-hint: "[--demo]"
disable-model-invocation: true
---

# Painel ao vivo do squad

Pedido: $ARGUMENTS

O painel é uma página local, servida por um script Python sem dependências, que lê o que os hooks gravam. Este comando, `/regras`, `/squad` e `/squad-retomar` já abrem o painel sozinhos, por um hook. Não rode o servidor por esta sessão. Responda ao usuário, em até 8 linhas:

1. O painel deve ter aberto no navegador, normalmente em http://127.0.0.1:8765. Se não abriu, num **terminal à parte**, na raiz do projeto: `python3 .squad/bin/squad_painel.py`. Para não abrir sozinho: `- painel_automatico: nao` em `.squad/project.md`.
2. Só para conhecer: `python3 .squad/bin/squad_painel.py --demo` simula um run do desafio do repasse, sem custo.
3. O que aparece:
   - cada agente num cartão: missão, ação atual, última fala, modelo e custo;
   - a linha do tempo, com filtro por agente;
   - as etapas do run;
   - as perguntas do squad, com botões. Com a página visível, a pergunta vai para lá em vez do terminal; "Responder no terminal" devolve;
   - no fim, **Revisar entrega**: o que mudou, o diff e o botão que envia o branch e cria o PR no GitHub;
   - critérios de aceite, perguntas, tickets e relatórios;
   - **📄 Documentos**: perfil do projeto, regras, relatórios do run e o prompt de cada agente.
4. Run já terminado (por exemplo, do kit de benchmark): `python3 .squad/bin/squad_painel.py --raiz <pasta do workspace>` e o botão **▶ Replay**.

Se `.squad/bin/squad_painel.py` não existir, o projeto foi instalado com uma versão anterior à 5.1: rode `/data-squad:squad-init` (ou `python3 install.py <projeto> --force`) para atualizar.
