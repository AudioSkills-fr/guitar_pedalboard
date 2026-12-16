"""
Mon gain : la toute première pédale, celle de la vidéo sur le gain.

Pour créer ta propre pédale, pars de ce fichier :
  1. copie-le dans model/ sous un autre nom (ex. ma_pedale.py) ;
  2. change le nom de la classe et `name` (le nom affiché sur la pédale) ;
  3. ajoute-la dans model/registry.py, avec exactement le même nom que `name`.

Si tu changes `parameters`, adapte aussi `presets` : chaque nom utilisé dans
un preset doit exister dans `parameters`. Le premier preset est celui qui est
chargé quand on ajoute la pédale (ici « Boost », gain 2.0) ; sans `presets`,
c'est la valeur par défaut de chaque Parameter.

`process` doit toujours finir par un `return` : le son traité, de la même
longueur que `buffer`.
"""
from model.base_effect import AudioEffect, Parameter


class MonGain(AudioEffect):
    name = "Mon gain"
    description = "Monte ou baisse le volume."
    parameters = [
        Parameter("gain", "Gain", 0.0, 4.0, 1.0),
    ]
    presets = {
        "Boost": {"gain": 2.0},
        "Doux": {"gain": 0.5},
    }

    def process(self, buffer, sample_rate):
        gain = self.values["gain"]
        return buffer * gain
