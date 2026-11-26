# German Application Documents Playbook: Module Handbook, Tabular CV & Motivation Letter

## 1. Writing the English Module Handbook (`课程描述`) from Scratch

Most Chinese universities do NOT publish an official English *Modulhandbuch*. When a student only has a Chinese transcript or brief syllabus, call **`generate_module_handbook_template`** first to build the structural skeleton, then help them populate each core course following these strict German academic standards:

### Mandatory Fields German Committees Check
1. **Credit & Workload Formula on Page 1**:
   - Explicitly explain: `1 Chinese Credit = 16 (or 18) lecture/lab contact hours (Präsenzzeit) + ~32 hours independent study (Selbststudium)`.
   - Show equivalent ECTS (`ECTS_i = CN_Credit_i × 180 / Total_Grad_Credits` and `@240`).
2. **Learning Outcomes (*Qualifikationsziele*)**:
   - Write 2–4 action-oriented academic sentences ("Students are able to formalize..., prove..., design and analyze..."), NOT marketing slogans.
3. **Course Contents (*Inhalte*) — High Granularity Required**:
   - Never write vague 1-liners like `"This course teaches algorithms and programming"`.
   - List **6–12 concrete chapter-level technical topics** matching the actual textbook taught (e.g., for *Discrete Mathematics*: `Propositional logic, natural deduction, first-order predicate logic, equivalence relations, partial orders, lattices, Boolean algebra, Eulerian/Hamiltonian graphs, planar graphs`).
   - **Theoretical CS Rescue Tip**: If the student lacks a standalone *Automata & Computability* course, ensure **genuine theoretical chapters** taught inside *Compiler Construction* (Chomsky hierarchy, regular languages, DFA/NFA, pumping lemma, CFG, pushdown automata, LL/LR parsing), *Algorithm Design* (asymptotic complexity classes, P vs NP, polynomial-time reductions, NP-completeness proofs), and *Discrete Mathematics* (formal logic & proof techniques) are itemized clearly with approximate lecture-hour shares!
   - **Red Line**: NEVER invent topics the student never studied—APS examiners and KIT/TUM interviewers routinely test concepts written in the applicant's syllabus.
4. **Authentication**:
   - Export as a clean, **machine-searchable PDF** (not phone photos), with bookmarks by category if >20 pages, signed and stamped by the **Faculty Academic Office (`学院教务办`) or University Registrar (`教务处`)** BEFORE winter/summer campus holidays!

---

## 2. German Tabular CV (*Tabellarischer Lebenslauf*) Template & Rules

Always run **`validate_cv_timeline`** on the student's dates first. German offices require **`lückenlos` (gap-free)** chronology from high-school graduation (*Gaokao*) to the application date:

- **Length**: Strictly **1–2 pages A4**, clean two-column chronological layout (`YYYY.MM – YYYY.MM` on left, details on right).
- **Mandatory Sections**:
  1. **Personal Details** (Name, Email, Phone, Address, Nationality; photo is optional in English international Master's applications).
  2. **Education (*Bildungsweg*)** — Must include:
     - Bachelor's degree (University, Major, expected/graduation date, overall grade + German equivalent, Bachelor's thesis title & supervisor).
     - **High School Graduation / *Gaokao*** (`YYYY.MM – YYYY.MM`, High School Name, Province — required by `uni-assist` for *HZB* verification!).
  3. **Research & Academic Projects / Publications** (concise bullet points: problem, method/stack, measurable result).
  4. **Internships / Work Experience** (if any; explain post-graduation gaps ≥ 2 months explicitly, e.g., `2026.07 – Present: Preparation for APS Interview, IELTS & Independent Research Project`).
  5. **Skills & Certificates** (APS Certificate No. if obtained, IELTS/TOEFL/TestDaF with subscores, GRE subscores, programming languages).
  6. **Date, City & Signature** at bottom (`Shanghai, 10.05.2027` + signature).

---

## 3. Anti-Fluff German Motivation Letter (*Motivationsschreiben*) Rubric

German professors despise US-style personal statements. Enforce this 4-paragraph structure (500–750 words, max 1–1.5 pages A4):

| Paragraph | What to Write (German Style ✅) | What to Delete Immediately (US Clichés ❌) |
| :--- | :--- | :--- |
| **1. Direct Opening & Academic Anchor** (4–5 lines) | State exact program name, intake, current degree/university, and core academic focus in sentence 1. | *"Ever since dismantling a radio as a child..."*, Steve Jobs quotes, emotional storytelling. |
| **2. Technical Preparation & Thesis** (~35%) | Highlight 3–4 relevant core undergraduate modules (with grades/ECTS), Bachelor's thesis problem & methodology, and 1–2 concrete engineering/research artifacts. | Listing 15 course names without substance, or soft club leadership stories unrelated to the major. |
| **3. Concrete Fit with Target Program** (~40%) | Cite **exact specialization tracks**, **2–3 specific modules from the target program's latest *Modulhandbuch***, and **1–2 Chairs (*Lehrstühle* / research groups)** whose topics match your background. | *"Germany is famous for Industry 4.0 and rigorous spirit"*, quoting QS rankings, praising campus scenery. |
| **4. Post-Master Trajectory & Closing** (~15%) | Clear 3–5 year technical/R&D or Ph.D. research direction enabled by this curriculum; polite formal sign-off (`Yours sincerely`). | Overblown promises to "change humanity". |
