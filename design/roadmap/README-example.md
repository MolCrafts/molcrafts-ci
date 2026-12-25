<p align="center"><a href="https://molcrafts.github.io/Atomiverse/roadmap/"><picture><source media="(prefers-color-scheme: dark)" srcset="svg/readme-dark.svg"><img src="svg/readme-light.svg" alt="Atomiverse roadmap: 100 of 392 capabilities run on both CPU and CUDA" width="100%"></picture></a></p>

<details>
<summary><b>DFT</b> &nbsp;<sub>10 of 59 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/dft-dark.svg"><img src="svg/chapters/dft-light.svg" alt="10 on both backends, 26 on one, 17 partial, 6 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>10</sub></p>
<p><kbd>LSDA (Slater+VWN5)</kbd> <kbd>PBE</kbd> <kbd>Plane-wave DFT</kbd> <kbd>k-point RKS</kbd> <kbd>Periodic LDA / GGA</kbd> <kbd>Monkhorst–Pack k-mesh</kbd> <kbd>Block Davidson</kbd> <kbd>NC-UPF (KB)</kbd> <kbd>Explicit PW FFT grid</kbd> <kbd>FFT Poisson</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>26</sub></p>
<p><kbd>RKS / UKS</kbd> <kbd>ROKS</kbd> <kbd>RKS / UKS analytic gradient</kbd> <kbd>External CPU XC provider</kbd> <kbd>ROKS analytic gradient</kbd> <kbd>RKS / UKS Hessian</kbd> <kbd>BLYP</kbd> <kbd>B3LYP</kbd> <kbd>B2PLYP</kbd> <kbd>External scalar NC provider</kbd> <kbd>GPW DFT</kbd> <kbd>Γ-point RKS</kbd> <kbd>Γ / k-point UKS</kbd> <kbd>Periodic RI-MP2 / SCS-MP2 (Γ)</kbd> <kbd>Periodic analytic forces</kbd> <kbd>DFPT</kbd> <kbd>FD phonons / ω(q)</kbd> <kbd>Berry polarization</kbd> <kbd>MLWF</kbd> <kbd>NLCC (NC core correction)</kbd> <kbd>GTH PP</kbd> <kbd>Martyna–Tuckerman Poisson</kbd> <kbd>OT minimizer</kbd> <kbd>Multigrid collocation</kbd> <kbd>Metallic smearing</kbd> <kbd>Bands / DOS post-process</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>17</sub></p>
<p><kbd>RKS molecular energy</kbd> <kbd>RKS molecular gradient</kbd> <kbd>UKS molecular energy</kbd> <kbd>UKS molecular gradient</kbd> <kbd>PW92 correlation base</kbd> <kbd>PBEsol / revPBE / RPBE</kbd> <kbd>optB88</kbd> <kbd>Meta-GGA (TPSS, r2SCAN, …)</kbd> <kbd>ωB97M-V / ωB97M (no VV10)</kbd> <kbd>PBE0</kbd> <kbd>CAM-B3LYP</kbd> <kbd>Periodic DFT+U</kbd> <kbd>Periodic dispersion</kbd> <kbd>Periodic UMP2 / multi-k MP2</kbd> <kbd>Periodic dRPA / URPA</kbd> <kbd>Periodic G0W0 / UGW</kbd> <kbd>Periodic cell stress</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>6</sub></p>
<p><kbd>Molecular DFT+U / ΔSCF-DFT / GKS</kbd> <kbd>BP86 / other GGA catalog</kbd> <kbd>Other RSH / screened hybrids</kbd> <kbd>Other double hybrids</kbd> <kbd>HF-3c / PBEh-3c / …</kbd> <kbd>GAPW / PAW / USPP</kbd></p>
</details>

<details>
<summary><b>Post-HF</b> &nbsp;<sub>3 of 26 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/post-hf-dark.svg"><img src="svg/chapters/post-hf-light.svg" alt="3 on both backends, 13 on one, 1 partial, 9 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>3</sub></p>
<p><kbd>RMP2</kbd> <kbd>Frozen-core MP2</kbd> <kbd>SCS-MP2 / SOS-MP2</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>13</sub></p>
<p><kbd>UMP2</kbd> <kbd>ROMP2</kbd> <kbd>RMP2 / UMP2 analytic gradient</kbd> <kbd>RMP3</kbd> <kbd>RMP4(SDTQ)</kbd> <kbd>FCI (determinant-driven)</kbd> <kbd>CC2</kbd> <kbd>CCSD</kbd> <kbd>CCSD(T)</kbd> <kbd>CCSD nuclear gradient</kbd> <kbd>CASCI</kbd> <kbd>CASSCF</kbd> <kbd>SC-NEVPT2</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>1</sub></p>
<p><kbd>RI-MP2</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>9</sub></p>
<p><kbd>ROMP2 gradient</kbd> <kbd>MP2 Hessian</kbd> <kbd>Local / DLPNO / F12 MP2</kbd> <kbd>Selected / heat-bath CI</kbd> <kbd>CCSD(T) gradient / CCSD Hessian</kbd> <kbd>Open-shell / DF / F12 / local CC</kbd> <kbd>State-averaged CAS / RAS / GAS / DMRG</kbd> <kbd>CASPT2 / PC-NEVPT2 / QD-NEVPT2</kbd> <kbd>CASSCF analytic gradient</kbd></p>
</details>

<details>
<summary><b>Excited states</b> &nbsp;<sub>1 of 29 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/excited-states-dark.svg"><img src="svg/chapters/excited-states-light.svg" alt="1 on both backends, 20 on one, 2 partial, 6 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>1</sub></p>
<p><kbd>ΔSCF / MOM / IMOM</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>20</sub></p>
<p><kbd>CIS / TDA (RHF)</kbd> <kbd>TDHF / RPA (RHF)</kbd> <kbd>CIS(D)</kbd> <kbd>TDA-TDDFT (RKS)</kbd> <kbd>TDA-TDDFT (UKS)</kbd> <kbd>Full LR-TDDFT (RKS)</kbd> <kbd>Full LR-TDDFT (UKS)</kbd> <kbd>Spin-flip TDA / TDDFT</kbd> <kbd>ADC(2)</kbd> <kbd>ADC(2)-x</kbd> <kbd>IP-ADC(2) / EA-ADC(2)</kbd> <kbd>EOM-EE-CCSD</kbd> <kbd>EOM-IP / EA-CCSD</kbd> <kbd>EOM-SF-CCSD</kbd> <kbd>EOM-CC2</kbd> <kbd>TD-DFTB</kbd> <kbd>G0W0 (spectral)</kbd> <kbd>Direct RPA</kbd> <kbd>BSE@G0W0</kbd> <kbd>One-shot GF2</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>2</sub></p>
<p><kbd>CIS/TDA analytic forces</kbd> <kbd>TDA NAC vectors</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>6</sub></p>
<p><kbd>Real-time / CVS / REW TDDFT</kbd> <kbd>ADC(3) / CVS-ADC / ADC gradient</kbd> <kbd>EOM-DIP / DEA / CVS / STEOM / gradients</kbd> <kbd>TD-DFTB excited gradient / NAC</kbd> <kbd>sTDA / sTDDFT / sTDA-xTB</kbd> <kbd>Self-consistent GW / RPAX / SOSEX</kbd></p>
</details>

<details>
<summary><b>Semiempirical</b> &nbsp;<sub>15 of 47 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/semiempirical-dark.svg"><img src="svg/chapters/semiempirical-light.svg" alt="15 on both backends, 12 on one, 4 partial, 16 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>15</sub></p>
<p><kbd>AM1</kbd> <kbd>RM1</kbd> <kbd>NDDO one-center primitives</kbd> <kbd>NDDO two-center primitives</kbd> <kbd>MNDO</kbd> <kbd>PM3</kbd> <kbd>Nuclear forces (CHNO molecules)</kbd> <kbd>Analytic integral-derivative forces</kbd> <kbd>Evaluate composition</kbd> <kbd>Short BOMD / steepest-descent composition</kbd> <kbd>NVE energy conservation and time-step refinement</kbd> <kbd>Accepted electronic-history transactions</kbd> <kbd>Native Python AM1/RM1/MNDO/PM3</kbd> <kbd>Host edits between MD chunks</kbd> <kbd>Heat of formation (MOPAC-style)</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>12</sub></p>
<p><kbd>FD Hessian via vib::Hessian</kbd> <kbd>CPU NDDO SCF acceleration and input guard</kbd> <kbd>DFTB0</kbd> <kbd>DFTB2 (SCC)</kbd> <kbd>Collinear spin-DFTB2</kbd> <kbd>DFTB+U</kbd> <kbd>D3 dispersion (mol + Γ-PBC)</kbd> <kbd>Γ-point periodic DFTB2</kbd> <kbd>DFTB2 analytic gradient / stress</kbd> <kbd>TD-DFTB</kbd> <kbd>GFN0 / GFN1</kbd> <kbd>IPEA-xTB</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>4</sub></p>
<p><kbd>DFTB3</kbd> <kbd>Multi-k periodic DFTB2</kbd> <kbd>GFN2</kbd> <kbd>GFN2 AES (quadrupole) + self-consistent D4</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>16</sub></p>
<p><kbd>PDDG/MNDO, PDDG/PM3, PDDG/PM3-08</kbd> <kbd>PM3-CARB1 / ZNB / MAIS</kbd> <kbd>AM1/d / MNDO/d</kbd> <kbd>PM6 / PM7</kbd> <kbd>OM3</kbd> <kbd>NDDO UHF / COSMO / Γ-PBC</kbd> <kbd>DFTB3 γ^h (DampXH)</kbd> <kbd>DFTB3 Ewald γ</kbd> <kbd>Shell-resolved collinear spin</kbd> <kbd>DFTB-D3 three-body (ATM)</kbd> <kbd>DFTB-D3 triclinic cell</kbd> <kbd>SK beyond H/C/N/O</kbd> <kbd>On-site correction</kbd> <kbd>LC-DFTB / Fermi filling / GBSA</kbd> <kbd>Periodic / spin / ALPB / GBSA / CPCM-X / Fermi / sTDA-xTB</kbd> <kbd>GFN-FF</kbd></p>
</details>

<details>
<summary><b>Force fields</b> &nbsp;<sub>29 of 44 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/force-fields-dark.svg"><img src="svg/chapters/force-fields-light.svg" alt="29 on both backends, 6 on one, 2 partial, 7 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>29</sub></p>
<p><kbd>Harmonic bond / angle</kbd> <kbd>Cosine angle (Kremer–Grest bending)</kbd> <kbd>Multi/harmonic torsion (RB)</kbd> <kbd>CHARMM torsion</kbd> <kbd>Fourier torsion (Amber/GAFF multi-term)</kbd> <kbd>Harmonic improper</kbd> <kbd>CVFF improper (Amber/GAFF)</kbd> <kbd>Class2 quartic bond and angle, BondBond and BondAngle</kbd> <kbd>Class2 dihedral with all five cross groups</kbd> <kbd>Class2 improper with AngleAngle</kbd> <kbd>PCFF+ LJ 9-6 / long-range Coulomb</kbd> <kbd>LJ 12-6</kbd> <kbd>Buckingham / Morse</kbd> <kbd>Born (Fumi–Tosi)</kbd> <kbd>WCA / Yukawa</kbd> <kbd>FENE+WCA</kbd> <kbd>DPD</kbd> <kbd>Soft-core LJ / Coulomb</kbd> <kbd>Cut Coulomb</kbd> <kbd>Cut Coulomb special weights</kbd> <kbd>Screened Coulomb special weights</kbd> <kbd>Screened Coulomb weights in Python</kbd> <kbd>Fused LJ + screened Coulomb</kbd> <kbd>Open-z point-charge Ewald</kbd> <kbd>Direct Ewald / PME / SPME</kbd> <kbd>PPPM (Hockney–Eastwood, ik)</kbd> <kbd>Gaussian-charge Coulomb</kbd> <kbd>Steele 10-4-3 wall</kbd> <kbd>DPD</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>6</sub></p>
<p><kbd>OPLS torsion</kbd> <kbd>PIM induced dipoles (SCF)</kbd> <kbd>Extended-Lagrangian dipoles</kbd> <kbd>QEq fluctuating charge</kbd> <kbd>EAM</kbd> <kbd>Stillinger–Weber</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>2</sub></p>
<p><kbd>FENE bond</kbd> <kbd>r⁻⁴ attraction (force-shifted)</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>7</sub></p>
<p><kbd>OPLS / CMAP improper</kbd> <kbd>Periodic FMM as MD KSpace</kbd> <kbd>Reaction-field / Wolf / LJ-PME</kbd> <kbd>Drude / AMOEBA</kbd> <kbd>Tersoff / MEAM / ReaxFF / AIREBO</kbd> <kbd>MARTINI / SDK / IBI / …</kbd> <kbd>ML potentials (ANI, MACE, DeepMD, …)</kbd></p>
</details>

<details>
<summary><b>Electrodes</b> &nbsp;<sub>1 of 25 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/electrodes-dark.svg"><img src="svg/chapters/electrodes-light.svg" alt="1 on both backends, 22 on one, 1 partial, 1 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>1</sub></p>
<p><kbd>Gaussian electrode charge</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>22</sub></p>
<p><kbd>Const-pot BO (Cholesky)</kbd> <kbd>Const-pot CG</kbd> <kbd>MaZe (symplectic / adiabatic)</kbd> <kbd>Per-electrode Ψ + η</kbd> <kbd>Constant charge (conq)</kbd> <kbd>Electroneutrality (electrode / global)</kbd> <kbd>Thomas–Fermi metallicity</kbd> <kbd>Charge ASPC predictor</kbd> <kbd>Electrode atom forces / charging work</kbd> <kbd>Frozen electrode atoms</kbd> <kbd>QEq (bulk, ≠ electrode)</kbd> <kbd>MPI charge halo</kbd> <kbd>Piston electrode (P_z)</kbd> <kbd>Finite-field + single electrode</kbd> <kbd>Displacement D-field</kbd> <kbd>Constant-D polarization feedback</kbd> <kbd>PIM + XL dipoles</kbd> <kbd>Dipole ⊕ electrode joint SCF</kbd> <kbd>Electrode Q(t)</kbd> <kbd>Capacitance from ⟨δQ²⟩</kbd> <kbd>Potential profile Ψ(z)</kbd> <kbd>Voronoi volume / classical P</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>1</sub></p>
<p><kbd>C_QQ(τ) / elastance</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>1</sub></p>
<p><kbd>AIM / DAIM</kbd></p>
</details>

<details>
<summary><b>Molecular dynamics</b> &nbsp;<sub>26 of 50 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/molecular-dynamics-dark.svg"><img src="svg/chapters/molecular-dynamics-light.svg" alt="26 on both backends, 16 on one, 4 partial, 4 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>26</sub></p>
<p><kbd>Velocity Verlet</kbd> <kbd>Langevin (Schneider–Stoll)</kbd> <kbd>Nosé–Hoover (single chain)</kbd> <kbd>Nosé–Hoover chain (M-chain)</kbd> <kbd>Bussi / CSVR</kbd> <kbd>DPD thermostat</kbd> <kbd>NVELimit</kbd> <kbd>Linear momentum removal (LAMMPS fix momentum N linear 1 1 1)</kbd> <kbd>Fifth-order Gear predictor–corrector</kbd> <kbd>Gaussian isokinetic / flow / transverse thermostats</kbd> <kbd>Configurational Nosé–Hoover thermostat</kbd> <kbd>NVE / NVT / NPT</kbd> <kbd>NPH (LAMMPS fix nph)</kbd> <kbd>MTK NPT (diagonal)</kbd> <kbd>Berendsen barostat</kbd> <kbd>Temperature ramp</kbd> <kbd>SHAKE / RATTLE</kbd> <kbd>SETTLE</kbd> <kbd>Freeze atoms by type</kbd> <kbd>Constant E-field</kbd> <kbd>Oscillating E-field</kbd> <kbd>Constant-force pull</kbd> <kbd>Constant-velocity pull (prescribed motion)</kbd> <kbd>Uniaxial Deform</kbd> <kbd>NVT SLLOD xy shear through a box flip</kbd> <kbd>Harmonic-bond FD Hessian and projected normal modes</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>16</sub></p>
<p><kbd>Brownian dynamics</kbd> <kbd>Parrinello–Rahman NPT (full cell)</kbd> <kbd>Surface-tension NPT</kbd> <kbd>Virtual sites</kbd> <kbd>LINCS</kbd> <kbd>HF BOMD</kbd> <kbd>KS BOMD (Gaussian)</kbd> <kbd>GPW BOMD</kbd> <kbd>PW BOMD</kbd> <kbd>CPMD (GPW)</kbd> <kbd>Second-gen CPMD</kbd> <kbd>XL-BOMD</kbd> <kbd>PIMD skeleton</kbd> <kbd>FD Hessian (cpu::vib::Hessian, cuda::vib::Hessian)</kbd> <kbd>Normal modes</kbd> <kbd>RRHO thermochemistry</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>4</sub></p>
<p><kbd>rRESPA (LAMMPS run_style respa)</kbd> <kbd>NVT SLLOD (fix nvt/sllod + fix deform erate, remap v)</kbd> <kbd>AM1 BOMD</kbd> <kbd>DFTB / xTB MD</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>4</sub></p>
<p><kbd>General rigid bodies</kbd> <kbd>Lees–Edwards / heat flux</kbd> <kbd>RPMD / PILE / contraction</kbd> <kbd>FSSH / Ehrenfest</kbd></p>
</details>

<details>
<summary><b>Sampling</b> &nbsp;<sub>3 of 25 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/sampling-dark.svg"><img src="svg/chapters/sampling-light.svg" alt="3 on both backends, 12 on one, 5 partial, 5 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>3</sub></p>
<p><kbd>Umbrella (Distance / Angle)</kbd> <kbd>Umbrella (Dihedral)</kbd> <kbd>Umbrella (aligned RMSD)</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>12</sub></p>
<p><kbd>NVT Metropolis</kbd> <kbd>NPT-MC</kbd> <kbd>GCMC (μVT)</kbd> <kbd>Continuous-time kMC</kbd> <kbd>Weighted mover composition</kbd> <kbd>Local polymer rotations, pivot, reptation</kbd> <kbd>Multi-CV well-tempered metaD</kbd> <kbd>T-REMD</kbd> <kbd>H-REMD (λ ladder)</kbd> <kbd>Soft-core λ TI (dU/dλ)</kbd> <kbd>FEP (same soft-core path)</kbd> <kbd>Widom insertion</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>5</sub></p>
<p><kbd>CBMC / fixed-endpoint CBMC</kbd> <kbd>ConRot / parallel rotation</kbd> <kbd>Generalized reptation</kbd> <kbd>Atom identity exchange</kbd> <kbd>Well-tempered metaD (1D)</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>5</sub></p>
<p><kbd>Intra-chain / inter-chain concerted rotation for semicrystalline interphases</kbd> <kbd>Gibbs / Wang–Landau</kbd> <kbd>Multi-walker / OPES / ABF / REST2</kbd> <kbd>WHAM (multi-window)</kbd> <kbd>MBAR / absolute solvation / BAR campaigns</kbd></p>
</details>

<details>
<summary><b>Optimization</b> &nbsp;<sub>5 of 18 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/optimization-dark.svg"><img src="svg/chapters/optimization-light.svg" alt="5 on both backends, 7 on one, 1 partial, 5 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>5</sub></p>
<p><kbd>L-BFGS</kbd> <kbd>Polak–Ribière⁺ CG</kbd> <kbd>Fletcher–Reeves CG</kbd> <kbd>FIRE</kbd> <kbd>Cartesian coordinates</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>7</sub></p>
<p><kbd>Steepest descent</kbd> <kbd>Fixed Cartesian atoms</kbd> <kbd>Variable-cell (iso / aniso)</kbd> <kbd>CI-NEB</kbd> <kbd>Dimer</kbd> <kbd>Growing string</kbd> <kbd>IRC</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>1</sub></p>
<p><kbd>Variable-cell (triclinic)</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>5</sub></p>
<p><kbd>Internal / redundant internals</kbd> <kbd>Constrained opt</kbd> <kbd>Eigenvector-following TS</kbd> <kbd>MECP / conical intersection</kbd> <kbd>Basin / minima hopping</kbd></p>
</details>

<details>
<summary><b>Observables</b> &nbsp;<sub>4 of 5 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/observables-dark.svg"><img src="svg/chapters/observables-light.svg" alt="4 on both backends, 1 on one, 0 partial, 0 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>4</sub></p>
<p><kbd>Thermo (set_thermo)</kbd> <kbd>XyzRecorder (extxyz via molpy)</kbd> <kbd>MrecRecorder (*.mrec, molpy MrecWriter)</kbd> <kbd>Density cube</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>1</sub></p>
<p><kbd>PressureSeries (SLLOD −P*)</kbd></p>
</details>

<details>
<summary><b>Multiscale</b> &nbsp;<sub>3 of 27 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/multiscale-dark.svg"><img src="svg/chapters/multiscale-light.svg" alt="3 on both backends, 14 on one, 2 partial, 8 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-0-dark.svg"><img src="svg/chapters/state-0-light.svg" alt=""></picture> <b>CPU and CUDA</b> <sub>3</sub></p>
<p><kbd>Mulliken</kbd> <kbd>AM1-BCC (GAFF) / ABCG2 (GAFF2)</kbd> <kbd>OBC-II generalized Born with ACE</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-1-dark.svg"><img src="svg/chapters/state-1-light.svg" alt=""></picture> <b>One backend</b> <sub>14</sub></p>
<p><kbd>Löwdin</kbd> <kbd>Merz–Kollman / CHELPG</kbd> <kbd>C-PCM / COSMO / IEF-PCM</kbd> <kbd>C-PCM free-energy forces</kbd> <kbd>Electrostatic embedding</kbd> <kbd>Polarizable embedding</kbd> <kbd>Two-layer ONIOM (subtractive)</kbd> <kbd>Link atoms</kbd> <kbd>QM/MM MD</kbd> <kbd>Fixed point-charge embedding</kbd> <kbd>Uniform external E-field</kbd> <kbd>ECP</kbd> <kbd>x2c-1e</kbd> <kbd>Counterpoise correction</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>2</sub></p>
<p><kbd>Mechanical embedding</kbd> <kbd>QM/MM geometry opt</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>8</sub></p>
<p><kbd>NPA / Hirshfeld / RESP / Gasteiger</kbd> <kbd>QEq (population analysis)</kbd> <kbd>SMD / other GB models / PB / nonequilibrium PCM</kbd> <kbd>3-layer ONIOM / periodic / PME QM/MM</kbd> <kbd>Excited-state QM/MM</kbd> <kbd>DKH / ZORA / SOC / 4c</kbd> <kbd>FDE / DMET / PBE embedding</kbd> <kbd>SAPT / EDA families</kbd></p>
</details>

<details>
<summary><b>Hartree–Fock</b> &nbsp;<sub>0 of 37 on both backends</sub><br><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/hartree-fock-dark.svg"><img src="svg/chapters/hartree-fock-light.svg" alt="0 on both backends, 0 on one, 36 partial, 1 not started"></picture></summary>
<br>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-2-dark.svg"><img src="svg/chapters/state-2-light.svg" alt=""></picture> <b>Partial</b> <sub>36</sub></p>
<p><kbd>RHF molecular energy</kbd> <kbd>RHF analytic gradient</kbd> <kbd>UHF molecular energy</kbd> <kbd>UHF analytic gradient</kbd> <kbd>ROHF molecular energy</kbd> <kbd>ROHF analytic gradient</kbd> <kbd>GHF molecular energy</kbd> <kbd>GHF analytic gradient</kbd> <kbd>Complex spinor HF / X2C</kbd> <kbd>Dirac Coulomb HF</kbd> <kbd>Delta-SCF / MOM / IMOM</kbd> <kbd>RHF analytic Hessian</kbd> <kbd>UHF analytic Hessian</kbd> <kbd>ROHF finite-difference Hessian</kbd> <kbd>RHF static polarizability</kbd> <kbd>HF stability analysis</kbd> <kbd>Gamma-point periodic RHF</kbd> <kbd>k-point RHF</kbd> <kbd>k-point UHF</kbd> <kbd>DIIS</kbd> <kbd>Linear damping</kbd> <kbd>Level shift</kbd> <kbd>SOSCF</kbd> <kbd>Canonical orthogonalization</kbd> <kbd>Hcore / MINAO initial guesses</kbd> <kbd>ASPC density prediction</kbd> <kbd>Spin squared analysis</kbd> <kbd>Spherical AO transformations</kbd> <kbd>RI-J</kbd> <kbd>RI-JK</kbd> <kbd>CFMM-J</kbd> <kbd>Native Rys ERI</kbd> <kbd>Device ERI</kbd> <kbd>Effective core potentials</kbd> <kbd>X2C one-electron</kbd> <kbd>SCF diagonalization</kbd></p>
<p><picture><source media="(prefers-color-scheme: dark)" srcset="svg/chapters/state-3-dark.svg"><img src="svg/chapters/state-3-light.svg" alt=""></picture> <b>Not started</b> <sub>1</sub></p>
<p><kbd>Direct-SCF spinor GHF</kbd></p>
</details>
