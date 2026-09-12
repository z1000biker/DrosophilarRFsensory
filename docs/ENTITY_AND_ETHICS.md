# Entity, terminology and ethical scope

## Recommended description

FlyBrain RF Explorer is a **connectome-driven virtual embodied agent operating
in an RF-derived sensory environment**. A longer form suitable for papers,
presentations and project descriptions is:

> A biomimetic, connectome-based artificial agent in which a simplified
> spiking simulation of the reconstructed adult male *Drosophila melanogaster*
> central nervous system is virtually embodied on a radio-frequency dial,
> receives RF-derived visual and mechanosensory-substitution inputs, and
> produces tuning actions from annotated descending-neuron activity.

This wording identifies four independent properties:

1. **Connectome-driven:** the internal graph is derived from measured neurons
   and synaptic connections rather than a network topology designed for radio.
2. **Virtual:** the body, position and movement exist in software.
3. **Embodied:** observation depends on the agent's current position, action
   changes that position, and the changed position determines the next
   observation.
4. **RF-derived environment:** the sensory scene originates in measured radio
   spectrum, even though it is converted into forms accepted by simulated fly
   sensory pathways.

“Biomimetic entity” is not wrong, but it is too broad to stand alone. The
project does more than imitate the appearance of an insect, yet it reconstructs
far less than a biological organism. “Connectome-driven virtual embodied
agent” locates it between an ordinary optimisation program and a physiological
digital organism without claiming either identity.

## Why it is not a digital twin

A digital twin normally represents a particular physical object with enough
state correspondence to monitor, predict or control that object's behaviour.
This project does not maintain a live correspondence with the source fly. The
electron-microscopy specimen is no longer a living system, and the dataset does
not contain its moment-to-moment membrane potentials, ion-channel states,
neuromodulator concentrations, metabolic condition, sensory-organ mechanics,
muscles or body-environment interaction.

The graph preserves a measured structural relation: which reconstructed
neurons connect, with an edge magnitude derived from synapse counts and a sign
derived from predicted neurotransmitter identity. The simulator supplies a
uniform leaky integrate-and-fire model and fixed numerical parameters. This is
a connectome-constrained model, not a state-matched replica of an animal.

## Why it is not a digital organism

An organism maintains itself, regulates internal variables, develops, consumes
energy, repairs damage and acts through a body whose physical constraints
shape perception. FlyBrain RF Explorer implements none of those processes. It
has a limited operational loop: observe an RF-derived scene, propagate spikes
through a structural graph, read selected descending populations and move on a
one-dimensional dial.

Calling it a “digital fly” is acceptable as an informal project name. In a
technical claim, use “fruit-fly-connectome-driven agent” or “MaleCNS-derived
spiking agent”.

## Why it is not a chimera or cyborg

A biological chimera contains cells or genetic material from distinct
organisms. A cyborg combines a living organism with technological components.
This project contains no living fly, tissue, implanted electronics or modified
sensory organ. All radio measurements occur in an external receiver and all
neural activity is numerical simulation.

The phrase “we gave a fly an RF sense” is a useful metaphor for public
communication only when it is immediately qualified: the recipient is a
software simulation based on a connectome, not a living animal.

## What is genuinely biological

The MaleCNS v1.0 reconstruction supplies neuronal identities, anatomical
annotations, synaptic partners and connection strengths derived from electron
microscopy. The project selects recognised populations such as DNa02, DNa01,
MDN, DNp09, JO-A and JO-B. Once external drive enters the selected sensory
populations, propagation follows the signed sparse graph constructed by the
pinned upstream `flycoinrh` pipeline.

These facts justify “connectome-based” and “biomimetic”. They do not justify
claims that every simulated spike is a measured biological event or that the
resulting trajectory predicts what an intact fly would do.

## What is engineered

The following elements were designed for this experiment:

- the conversion of RF frequency into horizontal visual position;
- the conversion of spectral power into image brightness;
- temporal persistence in the 256 × 892 retinal frame;
- the mapping of RF shape and stereo/RDS salience into JO-A/JO-B drive;
- the interpretation of DNa02 asymmetry as a tuning command;
- the numerical smoothing, deadband, polarity and frequency-step bounds;
- the choice of station objective and tie-breaking rules;
- the ±100 kHz external acquisition criterion;
- the use of the radio dial as the agent's virtual body and environment.

These choices are part of the apparatus. They must be reported because a
different sensory encoding or actuator can produce different behaviour from
the same connectome.

## RF sensing and biological meaning

Real *Drosophila melanogaster* has no RTL-SDR, antenna or known sensory receptor
that behaves like this project's radio front end. Johnston's organ detects
mechanical motion of the antenna and participates in hearing, wind and gravity
sensing. Here its reconstructed afferents are used as input routes for
engineered RF qualities. Stereo-pilot and RDS energy are not claimed to be
biological equivalents of sound categories.

The scientific object is sensory substitution: an artificial transducer
translates a foreign physical domain into the input coordinates of a biological
wiring graph. This implementation remains entirely computational after the
RTL-SDR measurement.

## Agency and choice

The system qualifies as an artificial agent because its actions alter future
observations in a closed loop. Words such as “seeks” and “chooses” describe
observable controller behaviour, not an inferred mental state. A run that
approaches the evaluation target demonstrates acquisition under the declared
apparatus. It does not establish desire, understanding, preference or
consciousness.

The target-selection algorithm and controller must also remain separate in
language. The evaluator calculates which station wins under `snr`, `bandwidth`
or `volume`; the controller never receives that frequency directly. The
connectome moves according to its sensory inputs. Success is assigned after an
action by comparing position with the withheld target.

## DNp09 and the difference between acquisition and lock

DNp09 is retained as an experimental stopping-related readout. Early data did
not show a useful relation between DNp09 firing and proximity to the selected
FM station. The default trial therefore stops when the external evaluator first
records acquisition and reports that reason explicitly. This is standard for a
time-to-acquisition experiment, but it is not autonomous neural lock.

Three claims must remain distinct:

- **acquisition:** the agent entered the evaluator's tolerance around the
  hidden target;
- **retention:** it remained inside that tolerance over subsequent steps;
- **neural lock:** a predeclared neural readout reliably indicated acquisition.

At present the first can be demonstrated in individual runs; the second needs
separate measurement; the third has not been established.

## Animal-research ethics

Running this repository does not expose, restrain, alter or experiment on a
living animal. It reuses a public dataset produced by prior biological
research. Consequently, operation of the software is not itself an animal
implantation or cybernetic-organism procedure. Dataset licence, attribution,
research integrity and accurate public description still apply.

A future project involving living flies, neural interfaces, genetic
modification, implanted electrodes or altered sensory organs would be a
different undertaking. Its permissibility would depend on the exact protocol,
institution, jurisdiction and applicable animal-welfare review. This repository
neither performs nor provides instructions for such work.

## Safe public wording

Recommended:

> I connected a radio-frequency environment to a neuron-by-neuron simulation
> constrained by the reconstructed connectome of an adult male fruit fly. The
> agent sees an RF panorama through simulated visual pathways and uses
> descending-neuron activity to move a virtual receiver across the FM band.

Acceptable short title:

> A fruit-fly connectome navigating the FM radio spectrum

Avoid without immediate qualification:

- “a real fly that senses RF”;
- “the first RF-sensitive animal”;
- “a complete uploaded fly brain”;
- “the fly understands radio stations”;
- “DNp09 proves that it knows when it is tuned”.

## Research classification

The project sits at the intersection of:

- computational neuroscience;
- connectomics;
- embodied artificial intelligence;
- neuromorphic and brain-inspired computation;
- sensory substitution;
- closed-loop autonomous control;
- software-defined radio and digital signal processing.

“Neuromorphic” is defensible at the software-model level because the controller
uses event-like spiking dynamics and biological connectivity. It should not be
read as a claim that the program runs on dedicated neuromorphic hardware.

