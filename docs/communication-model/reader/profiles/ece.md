# 👤 Reader profile: a graduate in Electronics and Communication Engineering

Status: **sample.** A knowledge and competence profile, to be copied and
completed for each draft that uses it.

This profile is a **semantic knowledge graph** of the subject, marked with
what one kind of reader holds. The reader has completed the compulsory
theory courses and projects of the four-year Bachelor of Engineering in
Electronics and Communication Engineering (ECE) at Chaitanya Bharathi
Institute of Technology (CBIT), Hyderabad. The structure follows
chitragupta's [communication model](../../COMMUNICATION-MODEL.md).

The graph has 178 elements: 102 the reader *works with* and 76 the reader
*knows of*. They are joined by 209 *requires* relations. **An element that
is not in the graph is new to this reader.**

**Scope.** Laboratory courses and elective courses are left out. The source
is CBIT's own syllabus, titled "Revised AICTE Model Curriculum with effect
from AY 2024-25", and not the model curriculum that AICTE itself publishes.

## 🕸 The graph at a glance

```mermaid
flowchart LR
  MA["Mathematics"]
  PB["Probability and random processes"]
  PH["Physics and engineering science"]
  CI["Circuits and electrical machines"]
  AN["Devices and analogue circuits"]
  DI["Digital design and VLSI"]
  SG["Signals and signal processing"]
  CO["Control systems"]
  FI["Fields, antennas and microwaves"]
  CM["Communication"]
  PR["Programming"]
  PC["Processors and microcontrollers"]
  NW["Networks and the Internet of Things"]
  MA -->|1| PB
  SG -->|2| PB
  MA -->|3| PH
  MA -->|2| CI
  PH -->|1| AN
  CI -->|5| AN
  DI -->|1| AN
  AN -->|3| DI
  PH -->|2| DI
  MA -->|3| SG
  CI -->|1| SG
  DI -->|1| SG
  PC -->|1| SG
  CI -->|1| CO
  MA -->|2| CO
  PH -->|1| FI
  CI -->|2| FI
  PB -->|3| CM
  SG -->|2| CM
  MA -->|1| CM
  FI -->|1| CM
  DI -->|2| PC
  PR -->|1| PC
  AN -->|1| PC
  DI -->|1| NW
  PR -->|1| NW
  PC -->|1| NW
```

Professional practice, the thirteenth region, has no relation to the others
and is not drawn.

## 🧑 Background

- Has completed eight semesters: mathematics, physics, circuits, devices,
  digital design, signals, control, electromagnetics, communication,
  processors, VLSI and networks.
- Has learnt **two** general-purpose languages. The reader works with Python
  and knows of C. Also writes Verilog, and assembly language for the 8051.
- Has done a one-semester mini project and a two-semester final project,
  alone or in a group of two or three, each with a report and a
  presentation.
- Has done two placements of three to four weeks. The first may have been an
  online course or training instead.
- Has not held an engineering job.
- Habits the programme expects: analyses from first principles, uses modern
  tools and knows their limits, works in a team, goes on learning.
- Uses the major theorems of calculus without having proved them.

## 📖 How to read the graph

| Part | Meaning |
| --- | --- |
| **element** | one concept (**C**), technique (**T**) or technology (**G**), with an id such as `SG6` |
| **works with** | can be used in a draft without a recap; drawn filled |
| **knows of** | needs a recap before a draft builds on it; drawn with a dashed outline |
| **requires** | the second element makes no sense without the first; the only relation that decides order. In a figure, the arrow runs from what is needed to what needs it |
| **applies, implements, part of** | other relations, listed in the tables and not drawn |
| **needs**, inside a box | a required element from another region |
| **†** | the syllabus states this order between the two courses |

**How a grade was assigned.** It follows the verb of the course outcome.

- **Works with:** *apply, solve, calculate, find, determine, estimate,
  predict, evaluate, assess, examine, investigate, analyse, characterise,
  design, develop, create, build, model, synthesise, implement, interface,
  draw, use, choose or select*.
- **Knows of:** *understand, explain, describe, discuss, demonstrate,
  illustrate, interpret, compare, classify, distinguish, relate, recall,
  identify, infer, outline, learn or study*, or a topic with no outcome of
  its own.

**How far to trust a relation.** Every *requires* relation between elements
was proposed by a language model. All of them are **proposed until you
accept them.** The syllabus states prerequisites only between whole courses.

| Support | Relations |
| --- | --- |
| † the syllabus names the first course's subject as a prerequisite of the second course | 46 |
| both elements are in the same course | 116 |
| no statement in the syllabus | 47 |

**Sources** give the course code without its "22" prefix, then unit (u) and
outcome (o). So `ECC10 u3, o2` is course 22ECC10, unit III, outcome 2. Page
numbers are PDF pages.

## 🔁 What a draft must recap

Take the element a draft builds on, follow its *Requires* column back, and
list what the reader only knows of. For CM10 (fading, link budget) that
gives PH2, FI1, FI6 and FI10. The list is an upper limit: a draft recaps the
ones its own argument uses.

## 📚 Already knows: the graph, region by region

### Mathematics

Courses: MTC02, MTC05, MTC08; semesters I to III, pages 6 to 7, 23 to 24, 38
to 39.

```mermaid
flowchart TB
  MA1["MA1 matrices, linear systems"]:::w
  MA2["MA2 eigenvalues"]:::w
  MA3["MA3 partial derivatives"]:::w
  MA4["MA4 integration"]:::w
  MA5["MA5 series, convergence"]:::w
  MA6["MA6 mean value theorems"]:::w
  MA7["MA7 gradient, div, curl"]:::w
  MA8["MA8 vector integrals"]:::w
  MA9["MA9 linear ODEs"]:::w
  MA10["MA10 numerical methods"]:::w
  MA11["MA11 Laplace transform"]:::w
  MA12["MA12 Z-transform"]:::w
  MA13["MA13 complex functions"]:::w
  MA14["MA14 partial DEs"]:::k
  MA15["MA15 Bessel functions"]:::k
  MA1 --> MA2
  MA3 --> MA7
  MA7 --> MA8
  MA4 --> MA8
  MA4 --> MA9
  MA9 --> MA10
  MA9 --> MA11
  MA5 --> MA12
  MA8 --> MA13
  MA5 --> MA13
  MA9 --> MA14
  MA3 --> MA14
  MA9 --> MA15
  MA5 --> MA15
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| MA1 | systems of linear equations by matrices; rank; linear independence | T | works with | – | – | MTC02 u1, o1 |
| MA2 | eigenvalues, eigenvectors and quadratic forms | T | works with | MA1 matrices, linear systems | – | MTC02 u1, o1 |
| MA3 | partial derivatives, Jacobians, maxima and minima in two variables | T | works with | – | – | MTC02 u3, o3 |
| MA4 | areas, lengths and volumes by integration | T | works with | – | – | MTC02 u4, o4 |
| MA5 | convergence of sequences and series | T | works with | – | – | MTC02 u5, o5 |
| MA6 | mean value theorems; curvature | C | works with | – | – | MTC02 u2, o2 |
| MA7 | gradient, divergence and curl | T | works with | MA3 partial derivatives | – | MTC05 u1, o1 |
| MA8 | line, surface and volume integrals; the theorems of Green, Gauss and Stokes, without proof | T | works with | MA7 gradient, div, curl, MA4 integration | – | MTC05 u1, u2, o2 |
| MA9 | linear ordinary differential equations | T | works with | MA4 integration | – | MTC05 u3, u4, o3, o4 |
| MA10 | numerical methods: bisection, Newton-Raphson, Euler, Runge-Kutta | T | works with | MA9 linear ODEs | applies MA5 series, convergence | MTC05 u5, o5 |
| MA11 | Laplace transform and its inverse, to solve differential equations | T | works with | MA9 linear ODEs | – | MTC08 u1, o1 |
| MA12 | Z-transform, to solve difference equations | T | works with | MA5 series, convergence† | – | MTC08 u2, o2 |
| MA13 | analytic functions, Cauchy's theorem, residues | T | works with | MA8 vector integrals, MA5 series, convergence† | – | MTC08 u4, u5, o4, o5 |
| MA14 | partial differential equations; the one-dimensional wave equation | T | knows of | MA9 linear ODEs, MA3 partial derivatives† | – | MTC08 u3, o3 |
| MA15 | Bessel functions | C | knows of | MA9 linear ODEs, MA5 series, convergence† | – | MTC08 u5 |

### Probability and random processes

Courses: ECC11; semester IV, pages 65 to 66.

```mermaid
flowchart TB
  PB1["PB1 probability, Bayes"]:::w
  PB2["PB2 distributions"]:::w
  PB3["PB3 moments"]:::w
  PB4["PB4 central limit theorem"]:::k
  PB5["PB5 random processes"]:::w
  PB6["PB6 power spectral density"]:::w
  PB1 --> PB2
  PB2 --> PB3
  PB3 --> PB4
  PB3 --> PB5
  PB5 --> PB6
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| PB1 | conditional probability, Bayes' theorem, random variables | T | works with | MA4 integration | – | ECC11 u1, objective 1 |
| PB2 | common distributions: uniform, exponential, Gaussian, Rayleigh, binomial, Poisson | C | works with | PB1 probability, Bayes | – | ECC11 u1, o2 |
| PB3 | expectation, moments, jointly distributed variables | T | works with | PB2 distributions | – | ECC11 u2, o2 |
| PB4 | central limit theorem, without proof | C | knows of | PB3 moments | – | ECC11 u2 |
| PB5 | random processes: stationarity, ergodicity, autocorrelation | C | works with | PB3 moments | – | ECC11 u3, o3 |
| PB6 | power spectral density; a linear system's response to a random input | T | works with | PB5 random processes, SG2 Fourier analysis, SG5 convolution, correlation | – | ECC11 u3, u5, o3, o5 |

### Physics and engineering science

Courses: PYC06, CYC01, CEC01, MEC01; semesters I and II, pages 8 to 9, 25 to
27, 34.

```mermaid
flowchart TB
  PH1["PH1 wave optics"]:::k
  PH2["PH2 static fields"]:::k
  PH3["PH3 lasers, optical fibre"]:::k
  PH4["PH4 quantum mechanics"]:::k
  PH5["PH5 energy bands, carriers"]:::k
  PH6["PH6 forces, equilibrium"]:::w
  PH7["PH7 moment of inertia"]:::w
  PH8["PH8 engineering drawing"]:::w
  PH9["PH9 cells, batteries"]:::k
  PH10["PH10 chemical bonding"]:::k
  PH11["PH11 polymers, photoresist"]:::k
  PH1 --> PH3
  PH1 --> PH4
  PH4 --> PH5
  PH6 --> PH7
  PH10 --> PH11
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| PH1 | interference, diffraction and polarisation | C | knows of | – | – | PYC06 u1, o1 |
| PH2 | electrostatic and magnetostatic fields; the laws of Laplace, Poisson and Biot-Savart | C | knows of | MA8 vector integrals | – | PYC06 u2, o2 |
| PH3 | lasers; optical fibre, numerical aperture, losses | G | knows of | PH1 wave optics | – | PYC06 u3, o3 |
| PH4 | wave function, Schrödinger equation, uncertainty principle, particle in a well | C | knows of | PH1 wave optics, MA9 linear ODEs | – | PYC06 u4, o4 |
| PH5 | energy bands, Fermi level, drift and diffusion | C | knows of | PH4 quantum mechanics | – | PYC06 u5, o5 |
| PH6 | free-body diagrams, equilibrium, friction, simple trusses | T | works with | – | – | CEC01 u1 to u3, o1 to o3 |
| PH7 | centroid and moment of inertia | T | works with | PH6 forces, equilibrium, MA4 integration | – | CEC01 u4, u5, o4, o5 |
| PH8 | orthographic and isometric drawing with CAD software | T | works with | – | – | MEC01 o3 to o5 |
| PH9 | free energy, cell potential, lithium batteries and fuel cells | C | knows of | – | – | CYC01 u2, o2 |
| PH10 | molecular orbitals, reaction rates, organic reactions, water treatment | C | knows of | – | – | CYC01 u1, u3, u4 |
| PH11 | polymers, nanomaterials, photoresists | C | knows of | PH10 chemical bonding | – | CYC01 u5, o5 |

### Circuits and electrical machines

Courses: EEC01, ECC03; semesters I and III, pages 10 to 11, 46 to 47.

```mermaid
flowchart TB
  CI1["CI1 Kirchhoff, nodal, mesh"]:::w
  CI2["CI2 network theorems"]:::k
  CI3["CI3 phasors, impedance"]:::w
  CI4["CI4 three-phase circuits"]:::w
  CI5["CI5 transients"]:::w
  CI6["CI6 resonance, Q-factor"]:::w
  CI7["CI7 coupled circuits"]:::w
  CI8["CI8 two-port networks"]:::w
  CI9["CI9 passive filters"]:::w
  CI10["CI10 network synthesis"]:::w
  CI11["CI11 transformer"]:::k
  CI12["CI12 electrical machines"]:::k
  CI13["CI13 wiring, safety"]:::k
  CI1 --> CI2
  CI1 --> CI3
  CI3 --> CI4
  CI1 --> CI5
  CI3 --> CI6
  CI3 --> CI7
  CI3 --> CI8
  CI6 --> CI9
  CI8 --> CI9
  CI5 --> CI10
  CI3 --> CI11
  CI3 --> CI12
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| CI1 | Kirchhoff's laws; nodal and mesh analysis | T | works with | MA1 matrices, linear systems | – | EEC01 u1; ECC03 u1, inferred from o3, o4 |
| CI2 | superposition, Thévenin, Norton, maximum power transfer, reciprocity, Millman, Tellegen | T | knows of | CI1 Kirchhoff, nodal, mesh† | – | ECC03 u1, o2 |
| CI3 | phasors, impedance, real and reactive power, power factor | T | works with | CI1 Kirchhoff, nodal, mesh | – | EEC01 u2, o2 |
| CI4 | balanced three-phase circuits | T | works with | CI3 phasors, impedance | – | EEC01 u2, o2 |
| CI5 | transients in RL, RC and RLC circuits, by Laplace transform | T | works with | CI1 Kirchhoff, nodal, mesh†, MA11 Laplace transform | applies MA11 Laplace transform | ECC03 u2, o3 |
| CI6 | resonance, Q-factor, bandwidth | C | works with | CI3 phasors, impedance† | – | ECC03 u4, o3 |
| CI7 | magnetically coupled circuits, and the dot convention | T | works with | CI3 phasors, impedance† | – | ECC03 u3, o4 |
| CI8 | two-port network parameters | T | works with | CI3 phasors, impedance† | – | ECC03 u4, o4 |
| CI9 | passive low-pass and high-pass filters | T | works with | CI6 resonance, Q-factor, CI8 two-port networks | – | ECC03 u5, o4 |
| CI10 | synthesis of Foster and Cauer forms | T | works with | CI5 transients | – | ECC03 u5, o5 |
| CI11 | single-phase transformer | G | knows of | CI3 phasors, impedance | – | EEC01 u3, o3 |
| CI12 | DC machines and three-phase induction motors | G | knows of | CI3 phasors, impedance | – | EEC01 u4, o4 |
| CI13 | wiring, earthing, protective switchgear, electrical safety | C | knows of | – | – | EEC01 u5, o5 |

### Devices and analogue circuits

Courses: ECC01, ECC07, ECC18; semesters III to V, pages 42 to 43, 57 to 58,
87.

```mermaid
flowchart TB
  AN1["AN1 pn diode, Zener"]:::k
  AN2["AN2 diode circuits"]:::w
  AN3["AN3 BJT"]:::k
  AN4["AN4 JFET, MOSFET"]:::w
  AN5["AN5 choosing a device"]:::w
  AN6["AN6 biasing"]:::w
  AN7["AN7 small-signal analysis"]:::w
  AN8["AN8 multistage amplifiers"]:::w
  AN9["AN9 negative feedback"]:::w
  AN10["AN10 oscillators"]:::k
  AN11["AN11 power amplifiers"]:::k
  AN12["AN12 tuned amplifiers"]:::k
  AN13["AN13 op-amp"]:::k
  AN14["AN14 op-amp circuits"]:::w
  AN15["AN15 555 timer, regulators"]:::k
  AN16["AN16 ADC, DAC"]:::k
  AN1 --> AN2
  AN1 --> AN3
  AN1 --> AN4
  AN3 --> AN5
  AN4 --> AN5
  AN3 --> AN6
  AN4 --> AN6
  AN6 --> AN7
  AN7 --> AN8
  AN8 --> AN9
  AN9 --> AN10
  AN7 --> AN11
  AN7 --> AN12
  AN9 --> AN13
  AN13 --> AN14
  AN14 --> AN15
  AN14 --> AN16
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| AN1 | pn-junction and Zener diode characteristics | C | knows of | PH5 energy bands, carriers† | – | ECC01 u1, o1 |
| AN2 | rectifiers with filters; clippers and clampers | T | works with | AN1 pn diode, Zener, CI1 Kirchhoff, nodal, mesh | applies AN1 pn diode, Zener | ECC01 u2, o2 |
| AN3 | bipolar junction transistor: configurations and characteristics | G | knows of | AN1 pn diode, Zener | – | ECC01 u3, o3 |
| AN4 | field-effect transistors: JFET and MOSFET characteristics | G | works with | AN1 pn diode, Zener | – | ECC01 u4, o4 |
| AN5 | choosing a device: SCR, UJT, tunnel diode, LED, photodiode, solar cell | T | works with | AN3 BJT, AN4 JFET, MOSFET | – | ECC01 u5, o5 |
| AN6 | biasing, operating point, bias stability | T | works with | AN3 BJT†, AN4 JFET, MOSFET†, CI1 Kirchhoff, nodal, mesh | – | ECC07 u1, u2, o1, o2 |
| AN7 | small-signal analysis of single-stage amplifiers | T | works with | AN6 biasing, CI8 two-port networks | – | ECC07 u1, u2, o3 |
| AN8 | multistage amplifiers; frequency response; hybrid-π model | T | works with | AN7 small-signal analysis | – | ECC07 u3, o3 |
| AN9 | negative feedback, in its four topologies | T | works with | AN8 multistage amplifiers | – | ECC07 u4, o4 |
| AN10 | RC phase-shift, Hartley, Colpitts and crystal oscillators | G | knows of | AN9 negative feedback, CI6 resonance, Q-factor | – | ECC07 u5, o5 |
| AN11 | class A, B and AB power amplifiers; heat sinks | G | knows of | AN7 small-signal analysis | – | ECC07 u5, o5 |
| AN12 | tuned amplifiers | G | knows of | AN7 small-signal analysis, CI6 resonance, Q-factor | – | ECC07 u5 |
| AN13 | operational amplifier, ideal and practical, and its parameters | G | knows of | AN9 negative feedback† | – | ECC18 u1, o1 |
| AN14 | op-amp circuits: summing, integrator, comparator, Schmitt trigger | T | works with | AN13 op-amp | applies AN13 op-amp | ECC18 u2, o2 |
| AN15 | 555 timer; 7805 and 723 voltage regulators | G | knows of | AN14 op-amp circuits | – | ECC18 u3, o3 |
| AN16 | digital-to-analogue and analogue-to-digital converters | G | knows of | AN14 op-amp circuits, DI1 number systems | – | ECC18 u3 |

### Digital design and VLSI

Courses: ECC10, ECC18, ECC24; one row from ECC16; semesters IV to VI, pages
63 to 64, 83, 88, 138 to 139.

```mermaid
flowchart TB
  DI1["DI1 number systems"]:::w
  DI2["DI2 Boolean minimisation"]:::w
  DI3["DI3 combinational blocks"]:::w
  DI4["DI4 flip-flops, counters"]:::w
  DI5["DI5 set-up, hold time"]:::w
  DI6["DI6 state machines"]:::w
  DI7["DI7 Verilog"]:::w
  DI8["DI8 stimulus block"]:::w
  DI9["DI9 logic families"]:::k
  DI10["DI10 MOSFET in circuits"]:::w
  DI11["DI11 CMOS logic design"]:::w
  DI12["DI12 layout, design rules"]:::k
  DI13["DI13 IC fabrication"]:::k
  DI14["DI14 memories, PLD, FPGA"]:::k
  DI15["DI15 RTL-to-layout flow"]:::k
  DI16["DI16 fault models, testing"]:::k
  DI17["DI17 SoC, ASIC"]:::k
  DI1 --> DI3
  DI2 --> DI3
  DI3 --> DI4
  DI4 --> DI5
  DI4 --> DI6
  DI4 --> DI7
  DI7 --> DI8
  DI2 --> DI9
  DI10 --> DI11
  DI3 --> DI11
  DI11 --> DI12
  DI4 --> DI14
  DI7 --> DI15
  DI12 --> DI15
  DI3 --> DI16
  DI15 --> DI17
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| DI1 | number systems, complements, fixed- and floating-point arithmetic | T | works with | – | – | ECC10 u1; ECC16 u1, o2 |
| DI2 | Boolean algebra; Karnaugh map and Quine-McCluskey minimisation | T | works with | – | – | ECC10 u1, o2 |
| DI3 | adders, decoders, encoders, multiplexers, comparators | T | works with | DI1 number systems, DI2 Boolean minimisation | – | ECC10 u2, o2 |
| DI4 | latches, flip-flops, counters, shift registers | T | works with | DI3 combinational blocks | – | ECC10 u3, o2 |
| DI5 | set-up time and hold time | C | works with | DI4 flip-flops, counters | – | ECC10 u3, o3 |
| DI6 | finite state machines, Mealy and Moore | T | works with | DI4 flip-flops, counters | – | ECC10 u3, o2; ECC24 u1, o1 |
| DI7 | Verilog at gate, dataflow, behavioural and switch level | G | works with | DI4 flip-flops, counters | – | ECC10 u4, u5, o4, o5 |
| DI8 | a stimulus block that exercises a Verilog design | T | works with | DI7 Verilog | part of DI7 Verilog | ECC10 u4, o4 |
| DI9 | TTL and CMOS logic families | G | knows of | AN3 BJT, AN4 JFET, MOSFET, DI2 Boolean minimisation | implements DI2 Boolean minimisation | ECC18 u4, o4 |
| DI10 | MOSFET behaviour in circuits: threshold voltage, body effect | C | works with | AN4 JFET, MOSFET† | – | ECC24 u3, o2 |
| DI11 | CMOS gates, pass transistors, transmission gates, dynamic and domino logic | T | works with | DI10 MOSFET in circuits, DI3 combinational blocks† | implements DI3 combinational blocks | ECC24 u3, u4, o4 |
| DI12 | stick diagrams, design rules, layout; scaling | T | knows of | DI11 CMOS logic design | – | ECC24 u3 |
| DI13 | integrated circuit fabrication steps | T | knows of | PH5 energy bands, carriers, PH11 polymers, photoresist | – | ECC24 u2, o3 |
| DI14 | RAM and ROM cells; PAL, PLA, CPLD and FPGA architectures | G | knows of | DI4 flip-flops, counters | – | ECC18 u5, o3; ECC24 u5, o5 |
| DI15 | logic synthesis, and the design flow from register-transfer level to layout | T | knows of | DI7 Verilog†, DI12 layout, design rules | – | ECC24 u1; ECC10 u5 |
| DI16 | stuck-at faults, D-algorithm, controllability and observability of a circuit | C | knows of | DI3 combinational blocks† | – | ECC24 u5, o5 |
| DI17 | system-on-chip and ASIC design | G | knows of | DI15 RTL-to-layout flow | – | ECC24 u5 |

### Signals and signal processing

Courses: ECC04, ECC17; semesters III and V, pages 48 to 49, 85 to 86.

```mermaid
flowchart TB
  SG1["SG1 signals, LTI systems"]:::w
  SG2["SG2 Fourier analysis"]:::w
  SG3["SG3 system transforms"]:::w
  SG4["SG4 poles, zeros, stability"]:::w
  SG5["SG5 convolution, correlation"]:::w
  SG6["SG6 sampling theorem"]:::k
  SG7["SG7 discrete-time Fourier"]:::w
  SG8["SG8 DFT, FFT"]:::w
  SG9["SG9 IIR filters"]:::w
  SG10["SG10 FIR filters"]:::w
  SG11["SG11 multirate processing"]:::k
  SG12["SG12 finite word length"]:::k
  SG13["SG13 DSP architecture"]:::k
  SG1 --> SG2
  SG1 --> SG3
  SG3 --> SG4
  SG1 --> SG5
  SG2 --> SG6
  SG6 --> SG7
  SG7 --> SG8
  SG5 --> SG8
  SG4 --> SG9
  SG7 --> SG9
  SG7 --> SG10
  SG5 --> SG10
  SG10 --> SG11
  SG9 --> SG12
  SG10 --> SG13
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| SG1 | classes of signals and systems; linear time-invariant system | C | works with | MA4 integration† | – | ECC04 u1, u3, o1 |
| SG2 | Fourier series, Fourier transform, spectra | T | works with | SG1 signals, LTI systems | – | ECC04 u1, u2, o1, o2 |
| SG3 | Laplace transform and Z-transform of systems, with region of convergence | T | works with | SG1 signals, LTI systems, MA11 Laplace transform, MA12 Z-transform | applies MA11 Laplace transform, MA12 Z-transform | ECC04 u3, u4, o3, o4 |
| SG4 | poles and zeros, stability, causality | C | works with | SG3 system transforms | – | ECC04 u3, u4, o3 |
| SG5 | impulse response, convolution, correlation | T | works with | SG1 signals, LTI systems | – | ECC04 u3 to u5, o5 |
| SG6 | sampling theorem | C | knows of | SG2 Fourier analysis | – | ECC04 u4, o4 |
| SG7 | discrete-time Fourier series and transform | T | works with | SG6 sampling theorem | – | ECC04 u4, o4 |
| SG8 | discrete Fourier transform; radix-2 fast Fourier transform | T | works with | SG7 discrete-time Fourier†, SG5 convolution, correlation† | – | ECC17 u1, o1 |
| SG9 | IIR filter design, Butterworth and Chebyshev | T | works with | SG4 poles, zeros, stability†, SG7 discrete-time Fourier†, CI9 passive filters† | – | ECC17 u2, o2 |
| SG10 | FIR filter design by windows | T | works with | SG7 discrete-time Fourier†, SG5 convolution, correlation† | – | ECC17 u3, o3 |
| SG11 | decimation and interpolation | T | knows of | SG10 FIR filters | – | ECC17 u4, o4 |
| SG12 | finite word length effects: round-off, overflow, limit cycles | C | knows of | SG9 IIR filters, DI1 number systems | – | ECC17 u4 |
| SG13 | architecture of a digital signal processor, the TMS320C67xx | G | knows of | SG10 FIR filters, PC2 pipelining, RISC | – | ECC17 u5, o5 |

### Control systems

Courses: ECC09; semester IV, pages 61 to 62.

```mermaid
flowchart TB
  CO1["CO1 open and closed loop"]:::k
  CO2["CO2 transfer function"]:::w
  CO3["CO3 time response"]:::w
  CO4["CO4 Routh, root locus"]:::w
  CO5["CO5 Bode, Nyquist"]:::w
  CO6["CO6 PID, lead, lag"]:::w
  CO7["CO7 state-space model"]:::w
  CO8["CO8 state feedback"]:::w
  CO1 --> CO2
  CO2 --> CO3
  CO2 --> CO4
  CO2 --> CO5
  CO3 --> CO6
  CO5 --> CO6
  CO2 --> CO7
  CO7 --> CO8
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| CO1 | open- and closed-loop systems | C | knows of | – | – | ECC09 u1, o1 |
| CO2 | transfer function, block diagram reduction, signal flow graph | T | works with | CO1 open and closed loop, CI5 transients† | applies MA11 Laplace transform | ECC09 u1, o1, o2 |
| CO3 | time response of first- and second-order systems; steady-state error | T | works with | CO2 transfer function | – | ECC09 u2, o4 |
| CO4 | stability by the Routh-Hurwitz criterion and root locus | T | works with | CO2 transfer function | – | ECC09 u3, o3 |
| CO5 | Bode plot and Nyquist plot; gain and phase margins | T | works with | CO2 transfer function, MA13 complex functions† | – | ECC09 u4, o3, o4 |
| CO6 | P, PI and PID controllers; lead and lag compensators | T | works with | CO3 time response, CO5 Bode, Nyquist | – | ECC09 u2, u4, o5 |
| CO7 | state-space models | T | works with | CO2 transfer function, MA2 eigenvalues | – | ECC09 u5, o1 |
| CO8 | controllability, observability, state feedback | T | works with | CO7 state-space model | – | ECC09 u5, o5 |

### Fields, antennas and microwaves

Courses: ECC02, ECC08, ECC23; semesters III, IV and VI, pages 44 to 45, 59
to 60, 136.

```mermaid
flowchart TB
  FI1["FI1 Maxwell's equations"]:::k
  FI2["FI2 plane waves"]:::w
  FI3["FI3 line constants"]:::k
  FI4["FI4 matching, Smith chart"]:::w
  FI5["FI5 waveguides"]:::w
  FI6["FI6 antenna parameters"]:::k
  FI7["FI7 dipoles, loops"]:::w
  FI8["FI8 antenna arrays"]:::w
  FI9["FI9 microstrip, reflectors"]:::k
  FI10["FI10 wave propagation"]:::k
  FI11["FI11 S-parameters, couplers"]:::k
  FI12["FI12 microwave tubes"]:::k
  FI1 --> FI2
  FI3 --> FI4
  FI2 --> FI5
  FI2 --> FI6
  FI6 --> FI7
  FI7 --> FI8
  FI8 --> FI9
  FI3 --> FI9
  FI6 --> FI10
  FI5 --> FI11
  FI3 --> FI11
  FI11 --> FI12
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| FI1 | Maxwell's equations in integral and point form; boundary conditions | C | knows of | PH2 static fields† | – | ECC02 u1, o1 |
| FI2 | plane waves in lossy and lossless media; skin depth; reflection and refraction | T | works with | FI1 Maxwell's equations | – | ECC02 u2, o2 |
| FI3 | transmission line constants; phase and group velocity; open- and short-circuited lines | C | knows of | CI3 phasors, impedance | – | ECC02 u3, o3 |
| FI4 | reflection, standing wave ratio, stub matching, Smith chart | T | works with | FI3 line constants | – | ECC02 u4, o4 |
| FI5 | rectangular waveguide modes | C | works with | FI2 plane waves | – | ECC02 u5, o5 |
| FI6 | antenna gain, directivity, effective aperture; Friis equation | C | knows of | FI2 plane waves† | – | ECC08 u1, o1 |
| FI7 | dipoles and loops: radiation resistance and directivity | T | works with | FI6 antenna parameters | – | ECC08 u2, o2 |
| FI8 | linear antenna arrays | T | works with | FI7 dipoles, loops | – | ECC08 u3, o3 |
| FI9 | microstrip, reflector and smart antennas | G | knows of | FI8 antenna arrays, FI3 line constants† | – | ECC08 u4, o4 |
| FI10 | ground, sky and space wave propagation | C | knows of | FI6 antenna parameters | – | ECC08 u5, o5 |
| FI11 | scattering parameters; resonators, tees, couplers, circulators | C | knows of | FI5 waveguides†, FI3 line constants†, CI8 two-port networks | – | ECC23 u1, o1 |
| FI12 | klystron, magnetron, travelling-wave tube; Gunn diode | G | knows of | FI11 S-parameters, couplers | – | ECC23 u2, o1 |

### Communication

Courses: ECC11, ECC15, ECC23; semesters IV to VI, pages 66, 81 to 82, 137.

```mermaid
flowchart TB
  CM1["CM1 noise"]:::w
  CM2["CM2 amplitude modulation"]:::w
  CM3["CM3 frequency modulation"]:::w
  CM4["CM4 pulse modulation"]:::k
  CM5["CM5 PCM, delta modulation"]:::k
  CM6["CM6 entropy, source coding"]:::w
  CM7["CM7 channel capacity"]:::k
  CM8["CM8 error control coding"]:::k
  CM9["CM9 ASK, FSK, PSK"]:::w
  CM10["CM10 fading, link budget"]:::w
  CM11["CM11 diversity, equalisation"]:::w
  CM12["CM12 cellular concepts"]:::k
  CM13["CM13 multiple access"]:::k
  CM14["CM14 GSM to LTE"]:::k
  CM2 --> CM3
  CM4 --> CM5
  CM6 --> CM7
  CM1 --> CM7
  CM7 --> CM8
  CM2 --> CM9
  CM1 --> CM9
  CM10 --> CM11
  CM9 --> CM11
  CM10 --> CM12
  CM12 --> CM13
  CM9 --> CM13
  CM13 --> CM14
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| CM1 | thermal and white noise; noise figure and noise temperature | T | works with | PB6 power spectral density | – | ECC11 u4, o4 |
| CM2 | amplitude modulation and its suppressed-carrier forms; superheterodyne receiver | T | works with | SG2 Fourier analysis† | – | ECC15 u1, o1 |
| CM3 | frequency and phase modulation | T | works with | CM2 amplitude modulation, MA15 Bessel functions | – | ECC15 u2, o2 |
| CM4 | pulse analogue modulation: PAM, PWM, PPM | T | knows of | SG6 sampling theorem† | – | ECC15 u3, o3 |
| CM5 | PCM and delta modulation; quantisation noise | T | knows of | CM4 pulse modulation | – | ECC15 u3, o3 |
| CM6 | entropy; Shannon-Fano and Huffman coding | T | works with | PB1 probability, Bayes† | – | ECC15 u4, o4 |
| CM7 | mutual information; channel capacity | C | knows of | CM6 entropy, source coding, CM1 noise† | – | ECC15 u4 |
| CM8 | error control coding | T | knows of | CM7 channel capacity | – | ECC15 u4 |
| CM9 | ASK, FSK, PSK and QPSK; bit error rate | T | works with | CM2 amplitude modulation, CM1 noise† | – | ECC15 u5, o5 |
| CM10 | path loss, multipath fading, a simple link budget | T | works with | FI10 wave propagation, PB2 distributions | – | ECC23 u4, o3 |
| CM11 | choosing a diversity or equalisation technique | T | works with | CM10 fading, link budget, CM9 ASK, FSK, PSK† | – | ECC23 u5, o4 |
| CM12 | cells, frequency reuse, hand-off, capacity | C | knows of | CM10 fading, link budget | – | ECC23 u3, o2 |
| CM13 | multiple access: FDMA, TDMA, CDMA, OFDM | T | knows of | CM12 cellular concepts, CM9 ASK, FSK, PSK† | – | ECC23 u3 |
| CM14 | GSM, GPRS, EDGE, 3G and LTE | G | knows of | CM13 multiple access | implements CM13 multiple access | ECC23 u5, o5 |

### Programming

Courses: CSC40, ITC24; semesters I and III, pages 12 to 13, 40 to 41.

```mermaid
flowchart TB
  PR1["PR1 algorithm, flowchart"]:::w
  PR2["PR2 Python data types"]:::w
  PR3["PR3 control flow, functions"]:::w
  PR4["PR4 searching, sorting"]:::w
  PR5["PR5 files, modules"]:::w
  PR6["PR6 NumPy arrays"]:::k
  PR7["PR7 C language"]:::k
  PR8["PR8 pointers, structures"]:::k
  PR9["PR9 stacks, queues"]:::w
  PR10["PR10 linked lists"]:::k
  PR11["PR11 trees, graphs"]:::k
  PR12["PR12 heaps, hashing"]:::k
  PR13["PR13 algorithm performance"]:::k
  PR1 --> PR2
  PR2 --> PR3
  PR3 --> PR4
  PR3 --> PR5
  PR3 --> PR6
  PR3 --> PR7
  PR7 --> PR8
  PR8 --> PR9
  PR8 --> PR10
  PR10 --> PR11
  PR9 --> PR11
  PR11 --> PR12
  PR4 --> PR13
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| PR1 | algorithm, flowchart, decision table | T | works with | – | – | CSC40 u1, o1 |
| PR2 | Python data types: numbers, string, list, tuple, set, dictionary | C | works with | PR1 algorithm, flowchart | – | CSC40 u2, objectives 1, 2 |
| PR3 | conditionals, loops, functions, scope, recursion, in Python | T | works with | PR2 Python data types | – | CSC40 u3, u4, o3 |
| PR4 | linear and binary search; selection and bubble sort | T | works with | PR3 control flow, functions | – | CSC40 u5, o4 |
| PR5 | reading and writing files; built-in modules | T | works with | PR3 control flow, functions | – | CSC40 u5, o5 |
| PR6 | one- and two-dimensional arrays, with NumPy | G | knows of | PR3 control flow, functions | – | CSC40 u4 |
| PR7 | C: types, control flow, arrays | G | knows of | PR3 control flow, functions† | – | ITC24 u1, o1 |
| PR8 | C functions, pointers, structures and unions; storage classes | C | knows of | PR7 C language | – | ITC24 u2, o2 |
| PR9 | stack and queue | T | works with | PR8 pointers, structures | – | ITC24 u3, o3 |
| PR10 | singly and doubly linked lists | T | knows of | PR8 pointers, structures | – | ITC24 u4, o4 |
| PR11 | binary trees and graphs, with their traversals | T | knows of | PR10 linked lists, PR9 stacks, queues | – | ITC24 u5, o5 |
| PR12 | heaps, hashing, minimum spanning trees | C | knows of | PR11 trees, graphs | – | ITC24 u4, u5 |
| PR13 | performance analysis of an algorithm | T | knows of | PR4 searching, sorting† | – | ITC24 u3 |

### Processors and microcontrollers

Courses: ECC16, ECC22; semesters V and VI, pages 83 to 84, 134 to 135.

```mermaid
flowchart TB
  PC1["PC1 CPU, instruction cycle"]:::k
  PC2["PC2 pipelining, RISC"]:::k
  PC3["PC3 input-output modes"]:::k
  PC4["PC4 memory hierarchy"]:::k
  PC5["PC5 8086"]:::w
  PC6["PC6 8051 programming"]:::w
  PC7["PC7 timers, interrupts"]:::w
  PC8["PC8 interfacing"]:::w
  PC9["PC9 ARM architecture"]:::k
  PC10["PC10 ARM7 peripherals"]:::w
  PC11["PC11 I2C, SPI"]:::k
  PC1 --> PC2
  PC1 --> PC3
  PC1 --> PC4
  PC1 --> PC5
  PC1 --> PC6
  PC6 --> PC7
  PC3 --> PC7
  PC7 --> PC8
  PC2 --> PC9
  PC9 --> PC10
  PC7 --> PC10
  PC7 --> PC11
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| PC1 | registers, instruction cycle, control unit, addressing modes | C | knows of | DI6 state machines† | – | ECC16 u2, u3, o1 |
| PC2 | pipelining; CISC against RISC | C | knows of | PC1 CPU, instruction cycle | – | ECC16 u3 |
| PC3 | programmed, interrupt-driven and direct-memory-access input and output | C | knows of | PC1 CPU, instruction cycle | – | ECC16 u3 |
| PC4 | memory hierarchy, cache mapping, virtual memory | C | knows of | PC1 CPU, instruction cycle, DI14 memories, PLD, FPGA | – | ECC16 u4, o3 |
| PC5 | the 8086: architecture and addressing modes | G | works with | PC1 CPU, instruction cycle | – | ECC16 u5, o5 |
| PC6 | 8051 programming in assembly and in C | T | works with | PC1 CPU, instruction cycle†, PR7 C language | – | ECC22 u1, u2, o2 |
| PC7 | timers, serial port and interrupts on the 8051 | T | works with | PC6 8051 programming, PC3 input-output modes† | – | ECC22 u2, o3 |
| PC8 | interfacing LEDs, relays, LCDs, sensors, converters and motors | T | works with | PC7 timers, interrupts, AN16 ADC, DAC | – | ECC22 u3, o4 |
| PC9 | ARM registers, pipeline, exceptions, instruction set, Thumb mode | G | knows of | PC2 pipelining, RISC† | – | ECC22 u4, o1 |
| PC10 | ARM7 (LPC2148) peripherals: general-purpose pins, PLL, on-chip ADC and DAC | T | works with | PC9 ARM architecture, PC7 timers, interrupts | – | ECC22 u5, o3 |
| PC11 | I2C and SPI buses | G | knows of | PC7 timers, interrupts | – | ECC22 u5 |

### Networks and the Internet of Things

Courses: ECC29, ECC30; semester VII, pages 187 to 190.

```mermaid
flowchart TB
  NW1["NW1 OSI, TCP/IP layers"]:::k
  NW2["NW2 CRC, Hamming code"]:::k
  NW3["NW3 sliding window"]:::w
  NW4["NW4 ALOHA, CSMA"]:::w
  NW5["NW5 Ethernet, Wi-Fi"]:::k
  NW6["NW6 routing"]:::w
  NW7["NW7 IP, congestion control"]:::k
  NW8["NW8 TCP, UDP"]:::w
  NW9["NW9 DNS, email, web"]:::k
  NW10["NW10 ciphers, security goals"]:::k
  NW11["NW11 IoT building blocks"]:::k
  NW12["NW12 M2M, SDN, NFV"]:::k
  NW13["NW13 Raspberry Pi systems"]:::w
  NW14["NW14 IoT design method"]:::w
  NW15["NW15 Django application"]:::w
  NW16["NW16 cloud for IoT"]:::k
  NW1 --> NW2
  NW2 --> NW3
  NW1 --> NW4
  NW4 --> NW5
  NW1 --> NW6
  NW6 --> NW7
  NW7 --> NW8
  NW3 --> NW8
  NW8 --> NW9
  NW1 --> NW10
  NW5 --> NW11
  NW9 --> NW11
  NW11 --> NW12
  NW11 --> NW13
  NW11 --> NW14
  NW9 --> NW15
  NW11 --> NW16
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| NW1 | the OSI and TCP/IP layered models; topologies | C | knows of | – | – | ECC29 u1, o1, o2 |
| NW2 | error detection and correction: CRC, Hamming code | T | knows of | NW1 OSI, TCP/IP layers, DI1 number systems | – | ECC29 u2 |
| NW3 | stop-and-wait and sliding window protocols | T | works with | NW2 CRC, Hamming code | – | ECC29 u2, o3 |
| NW4 | multiple access protocols: ALOHA, carrier sense | T | works with | NW1 OSI, TCP/IP layers | – | ECC29 u2, o3 |
| NW5 | Ethernet, Wi-Fi, Bluetooth and Zigbee standards; frame formats | G | knows of | NW4 ALOHA, CSMA | implements NW4 ALOHA, CSMA | ECC29 u2, o4 |
| NW6 | shortest-path, distance-vector and link-state routing | T | works with | NW1 OSI, TCP/IP layers, PR11 trees, graphs | – | ECC29 u3, o3 |
| NW7 | IPv4, IPv6, congestion control, quality of service | G | knows of | NW6 routing | – | ECC29 u3 |
| NW8 | TCP and UDP | G | works with | NW7 IP, congestion control, NW3 sliding window | applies NW3 sliding window | ECC29 u4, o3 |
| NW9 | DNS, email, file transfer, the web | G | knows of | NW8 TCP, UDP | – | ECC29 u5 |
| NW10 | security goals and attacks; symmetric and asymmetric ciphers | C | knows of | NW1 OSI, TCP/IP layers | – | ECC29 u5, o5 |
| NW11 | functional blocks, levels and protocols of the Internet of Things | C | knows of | NW5 Ethernet, Wi-Fi, NW9 DNS, email, web | – | ECC30 u1, o1 |
| NW12 | machine-to-machine systems, software-defined networks, function virtualisation | C | knows of | NW11 IoT building blocks | – | ECC30 u2, o2 |
| NW13 | a simple system on a Raspberry Pi, NodeMCU or BeagleBone | T | works with | NW11 IoT building blocks, PC11 I2C, SPI† | implements NW11 IoT building blocks | ECC30 u2, o2 |
| NW14 | the steps of an IoT design method | T | works with | NW11 IoT building blocks | – | ECC30 u4, o4 |
| NW15 | a simple Django web application | T | works with | NW9 DNS, email, web | – | ECC30 u5, o5 |
| NW16 | cloud storage and communication interfaces for IoT | G | knows of | NW11 IoT building blocks | – | ECC30 u5 |

### Professional practice

Courses: ECC28, ECC33 to ECC35, ECI01, ECI02, EGC01, EGC03, MBC01, MBC02,
CEM01, EEM01, EGM01; semesters I to VIII, pages 16, 29 to 30, 55, 67 to 71,
76 to 77, 131, 182 to 183, 215 to 218, 223 to 224, 238 to 241.

```mermaid
flowchart TB
  PP1["PP1 literature survey"]:::w
  PP2["PP2 technical report"]:::w
  PP3["PP3 technical talk"]:::w
  PP4["PP4 engineering project"]:::w
  PP5["PP5 professional letters"]:::w
  PP6["PP6 engineer's duties"]:::k
  PP7["PP7 demand and supply"]:::w
  PP8["PP8 cost, break-even"]:::k
  PP9["PP9 bookkeeping"]:::w
  PP10["PP10 capital budgeting"]:::w
  PP11["PP11 environment"]:::k
  PP12["PP12 human values"]:::k
  PP13["PP13 constitution, rural life"]:::k
  PP1 --> PP4
  PP2 --> PP4
  PP3 --> PP4
  PP7 --> PP8
  classDef w fill:#0c6a50,color:#fff
  classDef k fill:#fff,color:#8d5117,stroke:#8d5117,stroke-dasharray:4 3
```

| Id | Element | Kind | Grade | Requires | Other relations | Source |
| --- | --- | --- | --- | --- | --- | --- |
| PP1 | a survey of published literature on an assigned topic | T | works with | – | – | ECC28 o1; ECC34 o1 |
| PP2 | a technical report in a set format | T | works with | – | – | EGC01 u5, o5; ECC34 o5 |
| PP3 | a technical talk with slides, and answering questions | T | works with | – | – | ECC34 o2; EGC03 u2, o1 |
| PP4 | a project from proposal to report, with a supervisor | T | works with | PP1 literature survey, PP2 technical report, PP3 technical talk | – | ECC28 o1 to o5; ECC33 o3 to o5; ECC35 o3 to o5 |
| PP5 | formal letters, email, résumé, interview | T | works with | – | – | EGC01 u4, o4; EGC03 u5, o2 |
| PP6 | an engineer's responsibilities; plagiarism and academic ethics | C | knows of | – | – | ECI01 o1; ECI02 o1; EGC03 u4, o4 |
| PP7 | demand, supply and elasticity; simple numerical problems | T | works with | – | – | MBC01 u2, o1, o2 |
| PP8 | production and cost; market structures; break-even analysis | C | knows of | PP7 demand and supply | – | MBC01 u3, o3 |
| PP9 | double-entry bookkeeping and final accounts | T | works with | – | – | MBC01 u4, o4 |
| PP10 | capital budgeting, including discounted cash flow | T | works with | – | – | MBC01 u5, o5 |
| PP11 | ecosystems, pollution, environmental law, sustainable development | C | knows of | – | – | CEM01 u1 to u5 |
| PP12 | human values and professional ethics | C | knows of | – | – | EEM01 modules 1 to 4 |
| PP13 | the Indian constitution; rural institutions and development programmes | C | knows of | – | – | EGM01; MBC02 |

## 🛤 From this reader to a target

The targets are the author's choice and not part of a reader profile. A
draft's path starts at elements in this graph, passes through new ones, and
ends at the targets.

```mermaid
flowchart LR
  CO6["CO6 PID, lead, lag"] --> X2["new: discretised PID controller"]
  MA12["MA12 Z-transform"] --> X1["new: sampled-data control loop"]
  SG6["SG6 sampling theorem (recap)"] --> X1 --> X2 --> T["target: PID control loop on an ARM7 board"]
  PC10["PC10 ARM7 peripherals"] --> T
  AN16["AN16 ADC, DAC (recap)"] --> T
```

## 🚧 The edge of the graph

No compulsory theory course covers the topics below. A draft that needs one
must teach it, or choose a stronger profile. The second column proposes
where its path could start.

| New to this reader | A path could start from |
| --- | --- |
| version control, automated testing of software, code review | PR3, PR5 |
| classes and objects, exception handling | PR3 |
| processes and threads, the command line | PC3, PC4 |
| databases | PR2, PR5 |
| samples, confidence intervals, hypothesis tests | PB3, PB4 |
| constrained optimisation, singular value decomposition | MA2, MA3 |
| machine learning | MA2, MA3, PB3, PR6 |
| digital, nonlinear and adaptive control; system identification | CO5, CO7, MA12 |
| printed circuit layout, electromagnetic compatibility | AN14, FI4 |

## ❓ Diagnostic questions

A reader who fits this profile can answer both.

1. The open-loop gain of a unity-feedback system falls to 1 at a frequency
   where its phase is −150°. What is the phase margin, and what happens if
   the loop gains a further 40° of lag there? *(CO5)*
2. Here is a four-bit counter with synchronous reset, in Verilog. Write a
   stimulus block that shows it wrap from 15 to 0, and say what the
   flip-flops' set-up time limits. *(DI4, DI5, DI8)*

## 🚫 Ruled out

- **A student in the first two years.** They hold mathematics, circuits and
  signals, and not yet processors, VLSI or networks.
- **A computer science graduate.** They know software practice, operating
  systems and databases, and lack circuits, fields and signals.
- **An electrical and electronics graduate.** They share the first year and
  circuits, and go on to power systems and machines.
- **A specialist or an engineer with years in industry.** They work with
  much that is only known of here.

## 🧠 Expected misconceptions

Each is attached to the elements it concerns. The syllabus lists none, so
these are proposals and need a teacher's check. Each draft keeps the rows
that concern its targets.

| id | Misconception | Elements | Where the draft confronts it |
| --- | --- | --- | --- |
| X1 | "Current is used up as it goes round a circuit" | CI1 | *per draft* |
| X2 | "A Thévenin equivalent dissipates the same power inside as the circuit it replaces" | CI2 | *per draft* |
| X3 | "The two inputs of an op-amp are always at the same voltage" | AN13, AN14 | *per draft* |
| X4 | "Verilog statements run one after another, like C" | DI7 | *per draft* |
| X5 | "If the simulation is right, the hardware will be right" | DI5, DI8 | *per draft* |
| X6 | "Multiplying two DFTs gives ordinary convolution" | SG5, SG8 | *per draft* |
| X7 | "Sampling always loses information" | SG6 | *per draft* |
| X8 | "Uncorrelated means independent" | PB3 | *per draft* |
| X9 | "Feedback always makes a system more stable" | CO5, AN9, AN10 | *per draft* |
| X10 | "An antenna's gain adds power" | FI6 | *per draft* |
| X11 | "Phase velocity is the speed at which a signal travels" | FI3 | *per draft* |
| X12 | "A digital link has no noise problem" | CM5, CM9 | *per draft* |
| X13 | "In C, an array and a pointer are the same thing" | PR8 | *per draft* |

## 📝 Left for each draft

- **Wants to do with it**: what this reader will use the document for.
- **Special needs**: anything that constrains how they read.
- **The project**: the field of the final-year project, where the reader has
  most depth.
- **Where each misconception is confronted.**
- **The targets**, as elements that extend this graph.

## 🔎 Judgement calls to confirm

Ranked by how much they change the profile.

1. **The relations are proposals.** Start with the 47 that nothing in the
   syllabus supports. Each decides an order of explanation.
2. **The source is CBIT's syllabus.** For a general "AICTE graduate", check
   it against the curriculum that AICTE publishes.
3. **Leaving out laboratories lowers grades.** C pointers, linked lists, the
   op-amp, the bipolar transistor and PCM are *knows of*, because their
   theory outcomes only ask the student to understand, explain or compare. A
   real graduate has also practised them.
4. **The verb rule lowers some core topics.** Maxwell's equations, network
   theorems and the sampling theorem are *knows of* for the same reason. A
   teacher may want to raise them.
5. **"Analyse" counts as *works with*.** In this syllabus it usually means
   solving problems on paper.
6. **What counts as a laboratory.** Every course with "Lab" in its title is
   out, and so is the Digital Fabrication Workshop, whose content is a list
   of laboratory experiments. Engineering Graphics, Employability Skills,
   projects, the seminar and internships stay.
7. **No one has finished this syllabus yet.** The schemes for semesters VII
   and VIII are dated 2027-28, so the first full cohort graduates in 2028.
8. **CI1 is inferred.** Its outcomes say only "understand" and "recall", and
   later outcomes depend on it.
9. **First-year topics may have faded.** PH6 to PH10 have few or no
   relations to later elements.

## 📄 Basis

| Read | Pages |
| --- | --- |
| Programme outcomes | 2 to 3 |
| Schemes of instruction, semesters I to VIII | 5, 22, 37, 56, 79, 132, 185, 225 |
| Compulsory theory courses, graphics, projects and internships | the pages given with each region |
| The communication model: element kinds, relations, grades, path | [COMMUNICATION-MODEL.md](../../COMMUNICATION-MODEL.md) |

Two half-credit "up-skill certification" courses are compulsory, and the
syllabus gives them no content.

## 📜 Source and rights

The syllabus and its rights are recorded in
[REFERENCES.md](../REFERENCES.md). This profile restates topics in its own
words and cites the course and page for each.
