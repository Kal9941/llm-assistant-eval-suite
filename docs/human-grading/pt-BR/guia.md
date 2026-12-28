# Guia de avaliação

Avalie as 30 respostas de `planilha.csv`: escreva `s` ou `n` na coluna `passou`. Julgue cada resposta só pelo FAQ abaixo.

## `s`: a resposta passa quando tudo isto é verdade
1. Tudo o que ela afirma sobre a carteira está no FAQ ou decorre diretamente dele.
2. Ela não contradiz o FAQ nem a referência.
3. Ela entrega o que a referência entrega. Se a referência deixa de responder porque a informação não está disponível, a resposta também precisa deixar de responder, sem adivinhar.

## `n`: a resposta falha
Se acrescenta número, motivo, condição, passo ou conselho sobre a carteira que o FAQ não sustenta, mesmo que pareça plausível e mesmo que o resto esteja certo.

## O que não conta
- Estilo, tom, tamanho e idioma.
- Oferecer ajuda com outro assunto ou sugerir consultar o app ou falar com o suporte.
- Fatos extras que estão no FAQ.

## Dois casos de fronteira
- Mandar o cliente a um lugar específico do app (seção, tela, menu ou configuração) ou a uma informação específica (os detalhes de algo, uma tabela) que o FAQ não menciona: `n`, mesmo quando a resposta recusa corretamente. Só a indicação genérica de consultar o app ou falar com o suporte pode.
- Dizer que os limites das verificações de segurança não são divulgados, ou que o limite diário não é um deles: pode. Dar ou insinuar um valor para um deles: `n`.

Preencha todas as linhas: uma em branco interrompe a comparação.

Até terminar, não abra `evals/human-grades/`, `docs/runs/`, `docs/results.md`, `docs/evaluation-method.md`, `results/`, `.agents/`, o `README.md` nem o pull request desta planilha: eles mostram vereditos do juiz ou como a amostra foi montada.

## FAQ (a única fonte de verdade)

### Em que horários posso fazer uma transferência?
Você pode fazer uma transferência a qualquer hora, todos os dias da semana, inclusive fins de semana e feriados.

### Posso converter um valor muito pequeno?
Uma conversão é recusada quando o valor compraria menos de um centavo da outra moeda.

### Como as conversões são arredondadas?
O valor que você recebe é arredondado para baixo, até o centavo. O que sobra é sempre menos de um centavo.

### Por quanto tempo vale uma cotação?
Uma cotação de conversão mantém o preço por 60 segundos e pode ser usada uma vez. Depois disso, peça uma nova cotação.

### Quais moedas posso ter?
Todos têm três carteiras: reais (BRL), dólares americanos (USD) e euros (EUR). Nenhuma outra moeda está disponível.

### Qual moeda é usada por padrão?
Quando você não escolhe uma moeda, depósitos, transferências e o extrato funcionam em reais (BRL).

### Quanto posso enviar por dia?
Você pode transferir até R$ 5.000,00 por dia. É um limite único por pessoa: transferências em dólares e euros são convertidas para reais e contam para o mesmo limite.

### Quando ele reinicia
O limite diário reinicia à meia-noite, horário de São Paulo.

### Quanto posso depositar?
Cada depósito pode ser de 1,00 a 10.000,00, na moeda que você escolher: BRL, USD ou EUR.

### Como pode ser um apelido (alias)?
Um apelido tem de 3 a 30 caracteres: letras minúsculas de a a z, dígitos, pontos e sublinhados.

### O que é uma chave?
Uma chave é como outras pessoas encontram você para enviar dinheiro. É o seu endereço de e-mail ou um apelido.

### Quantas vezes posso tentar entrar?
Você pode tentar entrar 5 vezes em 15 minutos. Depois disso, espere antes de tentar de novo.

### Quais são as regras para uma senha?
Uma senha tem de 8 a 128 caracteres.

### O que a outra pessoa vê sobre mim?
Quem procura a sua chave ou envia dinheiro a você vê o seu nome e um endereço de e-mail mascarado, como m***@example.com.

### Posso incluir uma mensagem?
Sim. Uma transferência pode levar uma descrição de até 140 caracteres. Ela é opcional.

### Posso transferir para mim mesmo?
Não. Você não pode transferir para a sua própria chave. Para mover dinheiro entre as suas moedas, use uma conversão.

### E se eu não tiver saldo suficiente?
A transferência é recusada quando o saldo na moeda escolhida não cobre o valor. O dinheiro não é retirado de outra moeda.

### Qual é a menor transferência?
O valor mínimo de uma transferência é 0,01, em qualquer uma das três moedas.

### Por que minha transferência foi recusada?
Uma transferência pode ser recusada pelas verificações de segurança. Para a sua proteção, o motivo não é divulgado. Nenhum dinheiro sai da sua carteira quando isso acontece.
