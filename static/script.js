(function () {
  const picker = document.getElementById('species_picker');
  const reactantsInput = document.getElementById('reactants');
  const addBtn = document.getElementById('add_species_btn');
  const clearBtn = document.getElementById('clear_species_btn');

  if (!picker || !reactantsInput || !addBtn || !clearBtn) {
    return;
  }

  addBtn.addEventListener('click', function () {
    const value = picker.value.trim();
    if (!value) return;

    if (!reactantsInput.value.trim()) {
      reactantsInput.value = value;
    } else {
      reactantsInput.value = reactantsInput.value + ' + ' + value;
    }
  });

  clearBtn.addEventListener('click', function () {
    reactantsInput.value = '';
  });
})();
