# Methodology

OpenLift uses a **Bayesian Counterfactual** approach.

## The Model
We model the outcome $y_t$ in the test geo as a function of control geos $X_t$ and day-of-week effects.

$$ y_t = \mu_t + e_t, \quad e_t = \rho\, e_{t-1} + \epsilon_t, \quad \epsilon_t \sim \text{StudentT}(\nu, 0, \sigma) $$
$$ \mu_t = \alpha + X_t \beta + \text{dow}[t] + \delta\, t $$

The outcome and controls are standardised with pre-period statistics before fitting, so the priors do not depend on the KPI's units.

Where:
-   $\alpha$: Intercept
-   $\beta$: Coefficients for control geos (shrinkage priors $\mathcal{N}(0, 1)$)
-   $\text{dow}$: Day-of-week random effects
-   $\delta$: Linear trend of the test geo relative to its controls
-   $\rho$: Autocorrelation, so multi-day shocks are not counted as independent evidence

## Counterfactual
After fitting the model on the **PRE** period, we predict $\hat{y}_t$ for the **POST** period using the observed $X_t$ (control outcomes) in the post period.

The estimated lift at time $t$ is:
$$ \text{Lift}_t = y_t^{\text{obs}} - \hat{y}_t $$

## Uncertainty
By using PyMC, we generate posterior samples of every parameter. For each one we simulate an untreated path, including its autocorrelated noise, which gives the posterior predictive distribution for the Lift. We report the 90% High Density Interval (HDI).
