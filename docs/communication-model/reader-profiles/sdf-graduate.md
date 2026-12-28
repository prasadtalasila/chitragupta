# 👤 Reader profile: a developer with Software Development Fundamentals

Status: **sample.** A knowledge and competence profile, to be copied
and completed for each draft that uses it.

This profile describes a reader who has learnt what the ACM, IEEE-CS
and AAAI *Computer Science Curricula 2023* (CS2023) sets out under
**Software Development Fundamentals (SDF)**, and no more. It shows what
a reader profile looks like when it is derived from a published
curriculum.

## 📄 Basis

| Read | Pages | Why |
| --- | --- | --- |
| SDF knowledge area, in full | 229 to 234 | the subject of the profile |
| AL-Foundational: foundational data structures and algorithms | 88 to 90 | "see also" from SDF data structures and algorithms |
| AL-Complexity: complexity | 91 to 92 | "see also" from SDF algorithms |
| FPL-OOP: object-oriented programming | 130 to 131 | "see also" from SDF fundamentals |
| MSF-Discrete: discrete mathematics | 187 to 188 | "see also" from SDF's mathematics requirements |
| SE-Construction: software construction | 245 to 246 | "see also" from SDF fundamentals and practices |
| SEC-Foundations: foundational security | 257 to 258 | "see also" from SDF fundamentals and SDF ethics |
| SEC-Coding: secure coding | 259 to 260 | "see also" from SDF fundamentals |

SDF is 43 core hours, normally the first two programming courses
(CS1 and CS2). Nine of those hours are shared with the algorithms area
and are counted in SDF.

**How the cross-linked units were used.** SDF does not require them. A
"see also" points to where an SDF topic is taken further. So each
linked unit was read for two things: confirmation of what SDF already
covers, and the list of what lies just beyond it. That second list is
the [frontier](#-the-frontier-what-is-new-to-this-reader) below.

## ⚖ How the grades were assigned

The profile uses two grades. The grade follows the verb of the SDF
learning outcome, so that the rule can be checked and changed.

| Grade | Meaning | Assigned when |
| --- | --- | --- |
| **works with** | can be used in a draft without a recap | an SDF outcome asks the student to *develop, write, use, select, build, apply, trace or read* with it |
| **knows of** | needs a recap before it is built on | an SDF outcome asks only to *explain, understand or demonstrate* it, or it is an SDF topic with no outcome |
| *new* | not held | it appears only in a cross-linked unit |

CS2023 defines "develop" as design, write, test and debug.

Each element has a kind: **C** concept, **T** technique, **G**
technology. Sources give the knowledge unit, then topic (t) or outcome
(o) numbers.

## 🧑 Background

- At the end of first-year computer science: two introductory
  programming courses.
- Has programmed in **one** contemporary language with built-in
  dictionaries or maps. CS2023 names Python and Java as examples and
  fixes neither. *Set the language for each draft.*
- Has written modest-sized programs, mostly alone.
- Habits the curriculum expects: finds answers independently, tries
  language features out, wants to know how programs run, picks up new
  tools, persists with a bug, attends to detail.
- Mathematics: what school teaches of sets, relations, functions and
  logic. No proofs.

## 📚 Already knows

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
| runtime error, and exception handling | T | works with | t9, o10 |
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
| professional work ethics, and a code of conduct | C | knows of | t4, o4 |

### Mathematics (page 234)

| Element | Kind | Grade | Source |
| --- | --- | --- | --- |
| sets, relations, functions and logic, at school level | C | works with | mathematics requirements |

## 🚧 The frontier: what is new to this reader

Each row is a cross-linked unit. A draft that needs anything in the
last column must teach it, or choose a stronger profile.

| Unit | Already held, from SDF | New to this reader |
| --- | --- | --- |
| AL-Foundational | using the language's lists, stacks, queues, sets and maps; sorting, searching and traversal, as ideas | linked lists; deques; heaps and priority queues; how a hash table works and resolves collisions; adjacency lists and matrices; binary, search and balanced trees; the cost of particular sorts and searches; shortest paths; minimum spanning trees |
| AL-Complexity | efficiency as a notion; that algorithms differ in time and space | best, average and worst case; Big-O, Omega and Theta; the named complexity classes; P, NP and NP-complete; reductions |
| FPL-OOP | a simple class with fields, methods and a constructor; exception handling; data encapsulation, as an idea | object-oriented design; class hierarchies; inheritance and overriding; dynamic dispatch; visibility, interfaces and abstract classes; composition against inheritance; subtyping |
| SE-Construction | testing a module; module comments; style; debugging; using libraries | test-driven development; contracts, preconditions, postconditions and invariants; defensive coding; logging; test doubles and dependency injection; release management; DevOps |
| SEC-Foundations | a security mindset; a programmer's responsibility | confidentiality, integrity and availability; authentication and authorisation; threats, vulnerabilities and attack surfaces; denial of service; least privilege, defence in depth and zero trust |
| SEC-Coding | handling runtime errors; data types | common weaknesses; injection, including SQL injection; cross-site scripting; input validation and sanitisation; type safety as a security property; buffer and integer overflows; race conditions |
| MSF-Discrete | school-level sets, relations, functions and logic; recursion, in programs | cardinality; recursive definitions and recurrences; proof by induction and by contradiction; counting, permutations and combinations; modular arithmetic; predicate logic; graph theory; order notation |

**Also absent.** SDF and its "see also" links do not mention version
control, build tools, the command line, databases, networking,
operating systems or concurrency. A draft cannot assume any of them.

## ❓ Diagnostic questions

A reader who fits this profile can answer both.

1. Here is a twenty-line function with a loop and a dictionary. What
   does it return for this input, and in what order do its statements
   run?
2. You must count how often each word occurs in a text file. Which
   built-in data structure do you use, and what would be slower about
   a list?

## 🚫 Ruled out

- **Someone who has only used block-based or spreadsheet programming.**
  They need an introduction to programming first.
- **Someone who has taken a data structures and algorithms course.**
  They hold much of the frontier, so this profile would make a draft
  recap what they work with.
- **A practising software engineer.** They hold version control,
  teamwork and far more. See the first judgement call below.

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

## 📝 Left for each draft

- **Wants to do with it**: what this reader will use the document for.
- **Special needs**: anything that constrains how they read.
- **The programming language** the reader has used.
- **Where each misconception is confronted.**
- **The targets**, which are the author's choice and not part of a
  reader profile.

## 🔎 Judgement calls to confirm

Ranked by how much they change the profile.

1. **"Software engineer" is a generous label.** SDF is first-year
   material. This profile is a developer at the end of CS1 and CS2, not
   a working engineer. If the intended reader has also done software
   engineering courses, the SE knowledge area should be added.
2. **The verb rule.** "Explain" gives *knows of*. That puts sorting,
   searching and traversal at *knows of*, which a reader who has
   implemented a sort would exceed.
3. **Big-O is marked new.** SDF speaks only of a "notion" of
   efficiency, although three of its hours are shared with the
   algorithms area. If CS2 taught the notation, move it to *knows of*.
4. **Classes are assumed.** CS2023 says "if supported in the language".
   The profile assumes a language that has them.
5. **Tree and graph are inferred.** SDF names their traversal, not the
   structures.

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
