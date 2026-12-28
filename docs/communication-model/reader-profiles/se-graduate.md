# 👤 Reader profile: a graduate with Software Engineering fundamentals

Status: **sample.** A knowledge and competence profile, to be copied
and completed for each draft that uses it.

This profile describes a reader who has learnt what the ACM, IEEE-CS
and AAAI *Computer Science Curricula 2023* (CS2023) sets out under
**Software Development Fundamentals (SDF)** and then **Software
Engineering (SE)**. CS2023 describes the result as someone who can
"perform basic activities expected of a new hire on a software team".

## 📄 Basis

| Read | Pages | Why |
| --- | --- | --- |
| SDF knowledge area, in full | 229 to 234 | the prerequisite of the SE course |
| SE knowledge area, in full | 237 to 252 | the subject of the profile |
| SEP-Professional-Ethics: professional ethics | 276 to 277 | part of the SE course as CS2023 packages it |
| AL-Foundational: foundational data structures and algorithms | 88 to 90 | "see also" from SDF |
| AL-Complexity: complexity | 91 to 92 | "see also" from SDF |
| FPL-OOP: object-oriented programming | 130 to 131 | "see also" from SDF |
| MSF-Discrete: discrete mathematics | 187 to 188 | "see also" from SDF |
| SEC-Foundations: foundational security | 257 to 258 | "see also" from SDF |
| SEC-Coding: secure coding | 259 to 260 | "see also" from SDF and SE |
| SEC-Engineering: security analysis, design and engineering | 261 to 262 | "see also" from SE design |
| SEP-Communication: communication | 279 to 280 | "see also" from SE teamwork |
| SEP-Sustainability: sustainability | 281 | "see also" from SE requirements |
| SF-Reliability: system reliability | 296 | "see also" from SE design |
| DM-Modeling: data modeling | 116 to 117 | "see also" from SE design |
| MSF-Statistics: statistics | 190 | the SE area's mathematics requirement, marked desirable |

**Which tiers are held.** SDF is 43 hours, all of it CS Core, normally
the first two programming courses. CS2023 sorts SE topics into CS Core
(6 hours), KA Core (21 hours) and non-core. Its suggested SE course
takes 27 hours across eight units, which is the first two tiers
together. So this reader holds all of SDF and the CS Core and KA Core
of SE. The SE non-core topics are part of the
[frontier](#-the-frontier-what-is-new-to-this-reader). The ninth SE
unit, formal methods, is non-core throughout.

**How the cross-linked units were used.** Neither area requires them.
A "see also" points to where a topic is taken further. Each linked
unit was read for two things: confirmation of what SDF and SE already
cover, and the list of what lies just beyond. Professional ethics is
the exception, because the suggested SE course includes it.

## ⚖ How the grades were assigned

The profile uses two grades. The grade follows the verb of the
learning outcome, so that the rule can be checked and changed.

| Grade | Meaning | Assigned when |
| --- | --- | --- |
| **works with** | can be used in a draft without a recap | an outcome asks the student to *develop, write, use, select, build, apply, trace, read, follow, facilitate, collaborate, design, create, implement, adapt, refactor, automate or evaluate* with it |
| **works with** (concepts only) | as above | an outcome asks the student to *identify* the concept in a given case |
| **knows of** | needs a recap before it is built on | an outcome asks only to *explain, understand, demonstrate, describe, distinguish, compare, discuss or enumerate*, or it is a topic with no outcome |
| *new* | not held | it is non-core, or appears only in a cross-linked unit |

CS2023 defines "develop" as design, write, test and debug.

Kinds: **C** concept, **T** technique, **G** technology. Sources give
topic (t) or outcome (o) numbers within the unit named in the heading.

**Scale.** Every *works with* is at the scale CS2023 uses in its
outcomes: a modest-sized program, a small team, a small project, a
medium-size piece of code.

## 🧑 Background

- Has completed two introductory programming courses and one software
  engineering course of about 27 hours, with professional ethics.
- Has programmed in **one** contemporary language with built-in
  dictionaries or maps. CS2023 names Python and Java as examples and
  fixes neither. *Set the language for each draft.*
- Has probably worked on one team project with other novices. CS2023
  recommends this and warns about its limits.
- Has not held an engineering job. CS2023 notes that a month of
  full-time work gives more hours than the whole SE course.
- Habits the curriculum expects. As a programmer: finds answers
  independently, tries things out, wants to know how programs run,
  picks up new tools, persists with a bug. As an engineer:
  collaborative, professional, communicative, meticulous, responsible.
- Mathematics: what school teaches of sets, relations, functions and
  logic. No proofs. Introductory statistics is desirable and not
  assumed.

## 📚 Already knows: software development fundamentals

### Programming fundamentals (SDF-Fundamentals, 20 hours, pages 230 to 231)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| variable, primitive data type, expression and its evaluation | C | works with | t1, o1 |
| program state, and how statements change it | C | works with | t2, o13 |
| flow of control, and tracing it by hand | T | works with | t2, o13 |
| assignment, conditional and loop | C | works with | t3, o1 |
| basic input and output | T | works with | t3, o1 |
| function, and parameter passing | C | works with | t4, o2 |
| functional abstraction | T | works with | t4, course objective 1 |
| scope | C | knows of | t4 |
| data encapsulation | C | knows of | t4 |
| class, object and method: defining a simple class and creating objects | C | works with, if the language has classes | t4, o7 |
| file input and output, to keep data between runs | T | works with | t5, o4 |
| calling an API to read or update data, for example from the web | T | works with | t5, o6 |
| array or list; dictionary or map; set; tuple | C | works with | t6, o3 |
| the language's own libraries and frameworks | G | works with | t7, o5 |
| recursion, and when to use it | T | works with | t8, o8, o9 |
| runtime error, and exception handling for robust code | T | works with | t9, o10; SE-Construction o4 |
| reading a program and explaining what it does | T | works with | o11 |
| commenting and documenting a program or module | T | works with | t11, o12 |
| the vocabulary of programs: identifier, operator, operand | C | works with | o14 |
| a security mindset | C | knows of | t12 |

### Data structures (SDF-Data-Structures, 12 hours, pages 231 to 232)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| list, stack, queue, set, map; record or struct: *using* the ones the language provides, and their operations | C | works with | t1, o1 |
| choosing a data structure for a problem | T | works with | t2, o2 |
| how the choice of data structure affects performance | C | knows of | t3, o3 |
| string, and string processing | T | works with | t4, o4 |

### Algorithms (SDF-Algorithms, 6 hours, page 232)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| algorithm, and its role in a program | C | knows of | t1, o1 |
| algorithm efficiency, as a notion | C | knows of | t1 |
| one problem, several algorithms with different properties | C | knows of | o2 |
| sorting and searching | T | knows of | t2, o3 |
| tree traversal and graph traversal | T | knows of | t2, o3 |
| tree and graph, as structures | C | knows of | inferred from t2 |
| the effect of an algorithm on time and space | C | knows of | t3, o4 |

### Development practices (SDF-Practices, 5 hours, pages 232 to 233)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| testing a module, and designing test cases by more than one strategy | T | works with | t1, o1 |
| the limits of testing | C | knows of | o2 |
| a general-purpose IDE | G | works with | t2, o3 |
| a visual debugger, and debugging with it | G | works with | t2, o3 |
| style for readability: comments, indentation, naming | T | works with | t3, o4 |
| specifying what a module does, in natural language | T | works with | t4, o5 |

### Society, ethics and the profession (SDF-SEP, page 233)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| intellectual property rights in programs | C | knows of | t1, o1 |
| plagiarism, and when and how others' code may be used and disclosed | C | knows of | t2, o2 |
| a programmer's responsibility and liability within a team's solution | C | knows of | t3, o3 |

### Mathematics (page 234)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| sets, relations, functions and logic, at school level | C | works with | SDF mathematics requirements |

## 📚 Already knows: software engineering

### Teamwork (SE-Teamwork, 4 hours, pages 240 to 241)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| team communication: written and spoken, formal and informal | T | works with | t1, o1 |
| pair programming or swarming | T | works with | t3, o4 |
| code review, giving and receiving | T | works with | t3, o4; SE-Validation o11 |
| collaborating through version control | T | works with | t3, o4 |
| roles and responsibilities in a software team | C | works with | t4, o5 |
| team processes: task ownership, a meeting agenda, a work plan | T | works with | t5, o6, o7 |
| resolving a conflict in a team | T | works with | o3 |
| causes of team conflict; disagreeing about ideas, not people | C | knows of | t2, o2 |
| effort estimation | T | knows of | t5 |
| diversity and inclusivity in a team | C | knows of | t6, o8 |
| working with stakeholders: management, customers, users | C | knows of | t7, o9 |
| risks of distributed, hybrid and virtual teams | C | knows of | t8, o10 |

### Tools and environments (SE-Tools, 4 hours, pages 241 to 242)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| a version control tool, used in a small team | G | works with | t1, o3 |
| configuration items, and what belongs in version control | C | works with | t1, o3 |
| a static analysis tool | G | works with | t3; course objective |
| IDE facilities: refactoring, code search | G | works with | t7 |
| centralised and distributed version control | C | knows of | o1 |
| branching: development and release branches, trunk-based development | C | knows of | t1, o2 |
| merging and rebasing | T | knows of | t1 |
| reproducible builds and configuration | C | knows of | t1 |
| release management | C | knows of | t2, o2 |
| dynamic analysis tools | G | knows of | t3, o4 |
| build systems | G | knows of | t4 |
| continuous integration, as the ground truth for shared code | C | knows of | t4, o5 |
| dependency and package management | C | knows of | t4 |
| design diagrams, such as UML | G | knows of | t5 |
| code assistants in the IDE | G | knows of | t7 |
| choosing tools for a project | T | knows of | o6 |

### Product requirements (SE-Requirements, 2 hours, pages 242 to 243)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| functional requirement, written as a use case or user story | C | works with | t1, o4, o6 |
| non-functional requirement, or quality attribute | C | works with | t4, o6 |
| collecting requirements for a simple system | T | works with | t3, o4 |
| reading requirements: what is required, allowed or barred | T | works with | o3 |
| finding what must change when requirements are added | T | works with | o5 |
| properties of requirements: consistency, validity, completeness, feasibility | C | knows of | t2 |
| elicitation methods: surveys, interviews, behavioural analysis | T | knows of | t3, o1, o2 |
| risk identification and management, including ethical risk | C | knows of | t5 |
| communicating or formalising a specification | T | knows of | t6 |

### Software design (SE-Design, 5 hours, pages 243 to 244)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| levels of abstraction: architectural and detailed design | C | works with | t1, o2 |
| separation of concerns; information hiding | C | works with | t1, o3 |
| coupling and cohesion | C | works with | t1, o2 |
| design paradigms: layered decomposition, data-oriented, object-oriented, event-driven | C | works with | t2, o2 |
| standard architectures: client-server, microservices and REST, n-layer, pipes and filters, model-view-controller | C | works with | t2, o1 |
| component boundaries and dependencies | C | works with | t2, o4 |
| API design: consistency, composability, expandability | C | works with | t5, o5, o6 |
| contracts: preconditions, postconditions, invariants | C | works with | t5, t6, o5 |
| error reporting in an API | T | works with | t5, o5 |
| designing data structures behind a given API | T | works with | t8, o8 |
| requirement traceability | C | works with | t9, o9 |
| extending an existing design | T | works with | o7 |
| code smells, and code quality as distinct from correctness | C | works with | t4; SE-Refactoring o2 |
| programming in the large and in the small | C | knows of | t3 |
| structural and behavioural models of a design | C | knows of | t7 |

### Software construction (SE-Construction, 4 hours, pages 245 to 246)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| unit test for a small component | T | works with | t1, o1 |
| interface documentation, and comments on non-obvious code | T | works with | t2, o2 |
| a coding standard or style guide | T | works with | t3, o6 |
| test-driven development | T | knows of | t1; SE-Validation o8 |
| defensive coding and secure coding practices | T | knows of | t4, o5 |
| logging | T | knows of | t6 |
| integration strategies: top-down, bottom-up, sandwich | C | knows of | o7 |
| changing an existing code base, small or large | T | knows of | o8, o9 |

### Verification and validation (SE-Validation, 4 hours, pages 246 to 249)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| test plan, test matrix and test data for medium-size code | T | works with | t6, o6, o7 |
| automating the tests of a small project | T | works with | t8, o13 |
| a defect tracking tool, and reproducible defect reports | G | works with | t8, o16 |
| verification and validation, and the difference | C | knows of | t1, o2 |
| why tests matter as code evolves | C | knows of | t2, o1 |
| testing objectives: usability, reliability, conformance, performance, security | C | knows of | t3, o3 |
| kinds of test: unit, integration, system, acceptance, regression | C | knows of | t4, o4 |
| test code style: descriptive over free of repetition | C | knows of | t5 |
| test coverage, of code and of environments | C | knows of | t6, o15 |
| opaque-box and transparent-box testing | T | knows of | t7 |
| mocking and dependency injection | T | knows of | t7, o10 |
| coverage tools and fuzzing | G | knows of | t7, o12 |
| pre-commit and post-commit testing | C | knows of | t8, o14 |
| limits of testing for performance, concurrency, safety-critical and numeric code | C | knows of | t9, o17 |

### Refactoring and code evolution (SE-Refactoring, 2 hours, pages 249 to 250)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| Hyrum's Law: the implicit behaviour of an interface | C | works with | t1, o1 |
| backward compatibility, as a relation between provider and consumer | C | works with | t2, o3 |
| refactoring, with standard patterns such as rename, inline and extract | T | works with | t3, o4 |
| semantic versioning | C | works with | t4, o5 |
| technical debt | C | knows of | t3 |

### Software reliability (SE-Reliability, 2 hours, pages 250 to 251)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| reliability as probability of failure, or mean time between failures | C | knows of | t1 |
| fault and failure | C | knows of | t1 |
| reliability requirements differ by kind of software | C | knows of | t2, o1 |
| defects: injecting fewer and removing more | C | knows of | t3, t5, o3 |
| an error budget, against aiming to be error-free | C | knows of | t6 |
| why very high reliability is hard | C | knows of | o2 |

### Professional ethics (SEP-Professional-Ethics, pages 276 to 277)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| recognising an ethical issue in design, development or deployment | T | works with | o1, o2 |
| what being a professional entails: care, discipline, keeping up to date | C | knows of | t2, t3, o4 |
| codes of ethics and conduct, and their strengths and weaknesses | C | knows of | t4, o5; SDF-SEP t4 |
| accountability and liability for correctness, reliability and safety | C | knows of | t5, o3 |
| whether a product should be built at all | C | knows of | t5 |
| ethical dissent and whistleblowing | C | knows of | t10, o9 |
| time to market against professional standards | C | knows of | t15, o14 |

## 🚧 The frontier: what is new to this reader

A draft that needs anything in the last column must teach it, or
choose a stronger profile.

| Unit | Already held | New to this reader |
| --- | --- | --- |
| AL-Foundational | using the language's lists, stacks, queues, sets and maps; sorting, searching and traversal, as ideas | linked lists; deques; heaps and priority queues; how a hash table works and resolves collisions; adjacency lists and matrices; binary, search and balanced trees; the cost of particular sorts and searches; shortest paths; minimum spanning trees |
| AL-Complexity | efficiency as a notion; that algorithms differ in time and space | best, average and worst case; Big-O, Omega and Theta; the named complexity classes; P, NP and NP-complete; reductions |
| FPL-OOP | a simple class with fields, methods and a constructor; exception handling; information hiding; object-oriented design, as one paradigm among four | class hierarchies; inheritance and overriding; dynamic dispatch; visibility, interfaces and abstract classes; composition against inheritance; subtyping |
| MSF-Discrete | school-level sets, relations, functions and logic; recursion, in programs | cardinality; recursive definitions and recurrences; proof by induction and by contradiction; counting, permutations and combinations; modular arithmetic; predicate logic; graph theory; order notation |
| MSF-Statistics | nothing assumed | samples, mean and variance; confidence intervals; hypothesis testing |
| SE, non-core topics | the CS Core and KA Core topics above | prototyping to validate requirements; writing a full requirements specification; practised effort estimation; sequencing work to retire risk; design modelling with class, entity-relationship or sequence diagrams; measuring design quality; least privilege and fail-safe defaults; test doubles in practice; DevOps; fault estimation; performance testing and benchmarking; testing concurrent code; large-scale refactoring; reliability models, fault tolerance and monitoring |
| SE-Formal | contracts, stated informally | formal specification languages; model checkers and model finders |
| SEC-Foundations | a security mindset; a programmer's responsibility | confidentiality, integrity and availability; authentication and authorisation; threats, vulnerabilities and attack surfaces; denial of service; least privilege, defence in depth and zero trust |
| SEC-Coding | handling runtime errors; static analysis; that vulnerabilities exist | injection, including SQL injection; cross-site scripting; input validation and sanitisation; type safety as a security property; buffer and integer overflows; race conditions |
| SEC-Engineering | secure coding, as a notion | security and privacy engineering goals; threat and vulnerability analysis; attack surfaces and attack modes; trustworthy computing |
| SEP-Communication | team communication; documentation at the level of code | formal presentations; writing for customers, leadership or the public; accessible and culturally aware communication |
| SEP-Sustainability | non-functional requirements, as a category | environmental and social costs of implementation decisions; carbon footprint and e-waste; sustainable design guidelines |
| SF-Reliability | fault and failure; reliability, as a notion | reliability against availability; redundancy by retry, error-correcting codes and replication; journaling |
| DM-Modeling | designing data structures behind an API | the relational data model; entity-relationship modelling; semi-structured models such as JSON Schema |

**Also absent.** These pages name no particular tool: not Git, not a
test framework, not a continuous integration service. They mention an
"Agile-structured project" once and teach no named process. CS2023
says it deliberately gives less room to team leadership and project
management. Databases, networking, operating systems, the command line
and concurrency are outside this profile. A draft cannot assume any of
them.

## ❓ Diagnostic questions

A reader who fits this profile can answer both.

1. A library adds an optional field to a value it returns and raises
   its minor version. Is that change backward compatible, and how
   could a caller still break?
2. Here is a sixty-line component. Write two unit tests for it, and
   one review comment you would leave for its author.

## 🚫 Ruled out

- **Someone with programming courses only.** They hold the first half
  of this profile and none of the second.
- **Someone who has only used block-based or spreadsheet programming.**
  They need an introduction to programming first.
- **An engineer with years in industry.** They work with much that is
  only known of here: continuous integration, release management,
  operations.
- **A team lead or project manager.** CS2023 moves leadership and
  project management out of this area.
- **A specialist** in algorithms, formal methods, performance
  engineering or security.

## 🧠 Candidate misconceptions

Each draft keeps the rows that concern its targets, and fills in where
it confronts them.

| id | Misconception | Basis | Where the draft confronts it |
| --- | --- | --- | --- |
| M1 | "If the tests pass, the program is correct" | SDF-Practices o2 asks students to explain the limits of testing | *per draft* |
| M2 | "A list and a dictionary are interchangeable; the choice is a matter of taste" | SDF-Data-Structures o3 | *per draft* |
| M3 | "Recursion is only another way to write a loop" | SDF-Fundamentals o8 asks when recursion is the right tool | *per draft* |
| M4 | "Code that works and is on the web may be reused freely" | SDF-SEP o2 | *per draft* |
| M5 | "Assigning a list or an object to a second name makes a copy" | not from CS2023; a common finding in teaching programming | *per draft* |
| M6 | "Software engineering is programming, only more of it" | the SE preamble: it differs in time and in people | *per draft* |
| M7 | "Teamwork is as hard, or as easy, as my one course project was" | the SE overview warns that one project with other novices misleads | *per draft* |
| M8 | "A change is backward compatible if the documented interface is unchanged" | SE-Refactoring t1, t2 | *per draft* |
| M9 | "Verification and validation mean the same" | SE-Validation o2 | *per draft* |
| M10 | "Test code should avoid repetition as strictly as production code" | SE-Validation t5 | *per draft* |
| M11 | "More test coverage is always better" | SE-Validation o15: coverage is traded against how long tests take | *per draft* |

## 📝 Left for each draft

- **Wants to do with it**: what this reader will use the document for.
- **Special needs**: anything that constrains how they read.
- **The programming language** the reader has used.
- **The tools** the reader has used: version control, test framework,
  IDE, defect tracker.
- **Where each misconception is confronted.**
- **The targets**, which are the author's choice and not part of a
  reader profile.

## 🔎 Judgement calls to confirm

Ranked by how much they change the profile.

1. **Tiers.** All of SDF, and the CS Core and KA Core of SE, are held;
   SE non-core is new. This rests on the 27 hours of the suggested SE
   course. A reader from a programme that taught only the 6 CS Core
   hours of SE holds far less.
2. **Breadth over depth in SE.** Eight units share 27 hours, so more
   than half of the SE elements are *knows of*. That matches the
   verbs, but it means a draft will recap often.
3. **The verb rule.** "Explain" gives *knows of*, which puts sorting,
   searching and traversal there. "Identify" gives *works with* for a
   concept, which raises the design and refactoring concepts.
4. **All of SDF is assumed.** CS2023 names only SDF-Fundamentals as the
   prerequisite of the SE course.
5. **Big-O is marked new.** SDF speaks only of a "notion" of
   efficiency, although three of its hours are shared with the
   algorithms area.
6. **Classes are assumed.** CS2023 says "if supported in the language".
7. **Tree and graph are inferred.** SDF names their traversal, not the
   structures.
8. **Professional ethics.** The suggested course gives it 7 hours, but
   the unit's own table gives 4. Both tiers are treated as held, mostly
   at *knows of*.
9. **Not a practising engineer.** This is the new hire on the first
   day.

## 📜 Licence

CS2023 is copyright 2024 by ACM, IEEE and AAAI. Its copyright page
grants permission to use the guidelines for developing educational
materials and programs, and says other use needs specific permission.

- This profile restates topics in its own words and cites the unit and
  page for each. Using it to write educational drafts is within the
  stated permission.
- Publishing it in an MIT-licensed repository is a different use. Ask
  the ACM permissions office first, or keep the profile with the
  author's own drafts.

## 🔖 Reference

Kumar, A. N., Raj, R. K., Aly, S. G., Anderson, M. D., Becker, B. A.,
Blumenthal, R. L., Eaton, E., Epstein, S. L., Goldweber, M., Jalote, P.,
Lea, D., Oudshoorn, M., Pias, M., Reiser, S., Servin, C., Simha, R.,
Winters, T. and Xiang, Q. (2023). *Computer Science Curricula 2023*.
ACM Press, IEEE Computer Society Press and AAAI Press.
ISBN 979-8-4007-1033-9. <https://doi.org/10.1145/3664191>. The year is
as in the report's own citation line; its title page is dated
January 2024.
