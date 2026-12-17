# GRC questionnaire agent (fictional company)

**Velmora Payments is a fictional company.** All controls, evidence and answers are invented for this portfolio and do not describe any real organisation.

Velmora Payments, the fictional payment fintech from [iso27001-maturity-assessment-sample](https://github.com/Yahmedd/iso27001-maturity-assessment-sample), now gets security questionnaires from its own customers. This project answers them from one harmonized control set, so evidence is gathered once and reused for every framework.

## Plan

1. **One control set** (done): `harmonize.py` turns the NIS2, DORA and SOC 2 mappings from [nis2-dora-iso27001-mapping](https://github.com/Yahmedd/nis2-dora-iso27001-mapping) into one row per ISO/IEC 27001:2022 Annex A control. Result: 74 controls, 45 of them serve more than one framework.
2. **Evidence** (done): `evidence.csv` gives Velmora's (fictional) evidence, owner, last review date and status for all 74 controls, one year after its maturity assessment. Physical controls are partly inherited from the cloud provider, backed by its SOC 2 report. Seven controls are still open on purpose (cloud exit plan, forensics, ICT continuity test, awareness completion, second-region failover, secure coding standard, data masking in staging), so the agent has real gaps to flag. Readiness: NIS2 86%, DORA 88%, SOC 2 90% of mapped controls implemented.
3. **Knowledge base**: `build_kb.py` writes one document per control to `kb/` (status, evidence, owner, review date, and the NIS2, DORA and SOC 2 requirements it answers). `ingest_kb.py` loads them into the ISMS RAG platform in a separate collection and runs a test question.

   Retrieval test (top match for each customer question):

   | Question | Control numbers only | With Annex A control names |
   |---|---|---|
   | Do you have an exit strategy for your cloud providers? | A.5.23 (0.58) | A.5.23 Information security for use of cloud services (0.61), In progress |
   | Is multi-factor authentication enforced for all employees? | A.8.16 Monitoring (0.50), wrong | A.8.5 Secure authentication (0.57), Implemented |
   | How often do you test restoring your backups? | not tested | A.8.13 Information backup (0.37), Implemented |
   | Do you have a secure coding standard for developers? | not tested | A.8.28 Secure coding (0.57), Missing |

   With numbers only, the embedding model cannot tell what "A.8.5" is about, so the MFA question matched the wrong control. Adding the control name (`annex_a_titles.csv`) fixed it.
4. **Agent** (first version): `agent.py` reads `customer_questionnaire.csv` (20 questions a bank customer might send), retrieves the closest control for each, and drafts the answer from the recorded evidence only: Implemented gives "Yes", In progress gives "Partially", Missing gives "Not yet". No language model writes the text, so it cannot invent a control. It flags weak matches, close calls and anything not fully implemented. Output: `answers.csv` and `answers.md`.

   First run, checked by hand: 14 answers ready, 6 flagged. The top control was right for 16 of 20 questions. Four were wrong, and three of those were not flagged: the policy question matched compliance checks (A.5.36) instead of the policy itself (A.5.1); access reviews matched the access control policy (A.5.15) instead of access rights (A.5.18); the independent review question matched penetration testing (A.8.29) instead of A.5.35; and the incident notification question matched internal event reporting (A.6.8), although Velmora has no customer notification deadline on record. So a human still reviews every answer before it goes out, and better retrieval is the next improvement.
5. **Improve matching, measured on held-out questions**: both questionnaires now carry the expected control, and `agent.py` scores itself. Before changing anything I wrote `heldout_questionnaire.csv`, 15 questions with different wording, to catch overfitting. Then I added `customer_topics.csv` (plain customer wording for what each control covers) to every knowledge-base document, plus a check that flags "how often / within what time" questions when the evidence gives no number.

   | Question set | Before | After |
   |---|---|---|
   | Original 20 questions | 16/20 correct, 4 wrong and not flagged | 19/20 correct, 1 wrong and not flagged |
   | Held-out 15 questions | 9/15 correct, 5 wrong and not flagged | 9/15 correct, 6 wrong and not flagged |

   The original set improved, the held-out set did not: the topic phrases were written knowing the original questions, so part of that gain is overfitting. The number check did generalize (the incident notification question is now flagged).

   **Stronger embedding model.** Before testing it, I wrote a second held-out set (`heldout2_questionnaire.csv`, 15 new questions) that no change was tuned on. Both models were run on all three sets (`KB_MODEL` switches the model; each model gets its own database):

   | Question set | paraphrase-multilingual-mpnet-base-v2 | BAAI/bge-base-en-v1.5 |
   |---|---|---|
   | Original 20 questions | 19/20 | 18/20 |
   | Held-out 1 (15) | 9/15 | 11/15 |
   | Held-out 2 (15, fresh) | 9/15 | 13/15 |

   Later, the official ISO 27001 control titles and SOC 2 criteria were replaced by plain descriptions in my own words (copyright). With bge-base the scores became 19/20, 11/15 and 14/15: the plain wording is closer to how customers ask.

   bge-base is now the default: it barely changes on the set the topics were written for and is clearly better on new wording. The ISMS RAG platform itself keeps its multilingual model, because it must answer in French too. Remaining misses on the fresh set: "lost or stolen laptops" matched secure disposal (A.7.14) instead of endpoint devices (A.8.1), and "security events collected centrally" matched physical monitoring (A.7.4). The weak-match threshold (0.35) was set for the old model; bge scores sit around 0.6, so it no longer flags anything and needs recalibrating.
6. **Measure**: time to answer one questionnaire by hand versus with the agent, on the same questionnaire.

## Run it

```
py harmonize.py        # steps 1-2: control set + evidence -> controls.csv
py build_kb.py         # step 3a: controls.csv -> kb/*.txt
py ingest_kb.py ../isms-rag-platform "Do you have an exit strategy for your cloud providers?"
py agent.py ../isms-rag-platform     # step 4: customer_questionnaire.csv -> answers.md
```

`ingest_kb.py` needs the [ISMS RAG platform](https://github.com/Yahmedd/isms-rag-platform) and its requirements installed.

Writes `controls.csv`: Annex A control, the NIS2, DORA and SOC 2 requirements it serves, how many frameworks it covers, the requirements where ISO 27001 only partly covers the framework, and the status, evidence, owner and review date from `evidence.csv`. It also prints the readiness per framework.

## How it was built

Built with Claude Code as a coding assistant. The design, GRC method, test sets and evaluation are mine.

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): free for learning, research and personal use. Commercial use (consulting work for clients, inclusion in a paid product or service) needs my written permission: contact me through [ahmedmejbri.me](https://ahmedmejbri.me).

The framework mappings describe public regulations (NIS2, DORA) and summarise ISO/IEC 27001, ISO/IEC 42001 and SOC 2 in my own words; those standards themselves belong to their publishers.
