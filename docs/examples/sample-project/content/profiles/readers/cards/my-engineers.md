# ECE + ME

## Reader
An engineering graduate, mechanical or electronics. Has written small programs, in C or in Python, but not large software.
Wants: to help specify, build and question a digital twin of a real system.
Loses patience when: software knowledge is assumed ("you already know"), or a term from the other branch of engineering passes unexplained.

## Use freely
- calculus
- ordinary differential equations
- matrices
- eigenvalues
- probability
- Bayes' theorem
- the normal distribution
- free-body diagrams
- moment of inertia
- feedback
- PID
- transfer functions
- Bode plots
- sensors and actuators
- reading an engineering drawing
- small programs with loops, functions and arrays

## Remind in one clause
- resonance and damping
- time constant
- voltage, current and resistance
- partial differential equations
- analogue-to-digital conversion
- resolution against accuracy
- microcontroller
- computer networks in outline

## Explain at first use
### software
- API
- REST
- HTTP
- JSON
- database
- schema
- index
- broker
- publish/subscribe
- container
- version control
- DevOps
- what a listing in Python or YAML does
### machines
- fatigue
- stress
- stiffness
- bearing
- gearbox
- pump curve
- heat transfer
- finite elements
- computational fluid dynamics
### signals
- sampling theorem
- aliasing
- quantisation
- bus
- register
### models
- stiff equations
- Euler's step
- state-space form
- state machine
- random process
- Markov chain
- Petri net
- surrogate model
- confidence interval
- state estimation
- real-time factor
- digital twin

## Say which meaning is intended
- state: the values that fix what happens next, not thermodynamic
- model: may be equations, code, CAD or a device model
- controller: the computer, or the control law
- residual: measured minus predicted or the reverse; model or solver
- load: force, electrical power, or data traffic
- mode: operating, or vibration
- mesh, node: finite elements, circuits
- drift: of a sensor, of a machine, or a mean wear rate
- calibration: adjusting an instrument, or fitting a model
- stiff: widely separated time scales, not high stiffness
- service: software, not maintenance
- register: MODBUS or processor
- validate: a message, or a model
- plant: living, factory, or process

## Start from
- Value: a machine with sensors whose readings nobody acts on.
- Plant rig: a controller that reads a sensor and switches a pump.
- Model, shadow, twin: a room thermostat.
- Architecture: a motor drive with its sensor, controller and trip.
- Data: one reading on its way from a sensor to a stored table.
- Models: a warm body cooling, beside a capacitor discharging.
- Simulators: stepping that same cooling equation by hand.

## Wrong beliefs
- a live link or a screen of readings makes a digital twin
- a detailed three-dimensional model is a digital twin
- a smaller step or a finer mesh makes the model truer
- a sensor with more digits is more accurate
- closing the loop always makes a system more stable
- if the simulation is right, the hardware will be right
