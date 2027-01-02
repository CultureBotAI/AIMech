/* Client-side search, filtering, and sorting for AIMech concepts */
(function () {
  'use strict';

  function initBrowser() {
    var searchInput = document.getElementById('searchInput');
    var sortSelect = document.getElementById('sortSelect');
    var originSelect = document.getElementById('originSelect');
    var kindSelect = document.getElementById('kindSelect');
    var branchSelect = document.getElementById('branchSelect');
    var resetBtn = document.getElementById('resetFilters');
    var countEl = document.getElementById('matchCount');
    var totalEl = document.getElementById('totalCount');
    var table = document.getElementById('conceptTable');

    if (!table) return;

    // Generate the native URL vocabulary from the same source as the optional controls.
    var featureKeys = ["aliases", "sources", "mappings", "claims"];
    var stateLabels = {"inapplicable": "Inapplicable", "missing": "Not recorded", "present": "Recorded", "unassessed": "Not assessed"};
    var selectedContent = new Map();
    var contentControls = Array.from(document.querySelectorAll('[data-content-filter]'));
    var cohortCounts;
    var contentStatus = document.getElementById('contentUnavailable');
    var emptyResults = document.getElementById('emptyResults');

    var tbody = table.querySelector('tbody');
    var rows = Array.from(tbody.querySelectorAll('tr'));
    var totalRows = rows.length;
    var lastSort;
    var content = readContent();
    contentControls.forEach(function (control) {
      control.disabled = !content;
      if (!content) Array.from(control.options).forEach(function (option) {
        if (Object.hasOwn(stateLabels, option.value)) option.textContent = stateLabels[option.value];
      });
    });

    function readContent() {
      var panel = document.querySelector('.content-filter-panel');
      if (!panel || contentControls.length !== featureKeys.length ||
          !featureKeys.every(key => contentControls.some(control =>
            panel.contains(control) && control.dataset.contentFilter === key))) return null;
      try {
        var profile = JSON.parse(document.getElementById('contentProfile').textContent);
        var reader = window.MechContentFacets.create(profile);
        if (profile.features.length !== featureKeys.length ||
            !profile.features.every((feature, i) => feature.key === featureKeys[i])) return null;
        try {
          cohortCounts = reader.counts(rows.map(row => row.dataset.contentVector));
        } catch {
          var validate = reader.matching({});
          rows.forEach(function (row) {
            try {
              validate(row.dataset.contentVector);
            } catch {
              var strip = row.querySelector('.mech-content-strip');
              if (strip) strip.replaceWith(document.createTextNode('Content assessment unavailable'));
            }
          });
          return null;
        }
        return reader;
      } catch {
        return null;
      }
    }

    function sortRows(mode) {
      if (!tbody) return;
      var sorted = rows.slice().sort(function (a, b) {
        var nameA = a.getAttribute('data-name') || '';
        var nameB = b.getAttribute('data-name') || '';
        if (mode === 'name-desc') {
          return nameB.localeCompare(nameA);
        }
        if (mode === 'claims-desc') {
          var clDiff = (parseInt(b.getAttribute('data-claims') || '0', 10) || 0) -
                       (parseInt(a.getAttribute('data-claims') || '0', 10) || 0);
          return clDiff !== 0 ? clDiff : nameA.localeCompare(nameB);
        }
        if (mode === 'sources-desc') {
          var srcDiff = (parseInt(b.getAttribute('data-sources') || '0', 10) || 0) -
                        (parseInt(a.getAttribute('data-sources') || '0', 10) || 0);
          return srcDiff !== 0 ? srcDiff : nameA.localeCompare(nameB);
        }
        if (mode === 'origin-asc') {
          var origA = a.getAttribute('data-origin') === 'curated' ? 0 : 1;
          var origB = b.getAttribute('data-origin') === 'curated' ? 0 : 1;
          return origA !== origB ? origA - origB : nameA.localeCompare(nameB);
        }
        if (mode === 'id-asc') {
          var idA = a.getAttribute('data-id') || '';
          var idB = b.getAttribute('data-id') || '';
          return idA.localeCompare(idB);
        }
        return nameA.localeCompare(nameB);
      });
      sorted.forEach(function (row) {
        tbody.appendChild(row);
      });
      rows = sorted;
    }

    function applyFilters() {
      var typed = (searchInput ? searchInput.value : '').trim();
      var query = typed.toLowerCase();
      var sortMode = (sortSelect ? sortSelect.value : 'name-asc');
      var origin = (originSelect ? originSelect.value : 'all');
      var kind = (kindSelect ? kindSelect.value : 'all');
      var branch = (branchSelect ? branchSelect.value : 'all');
      contentControls.forEach(function (control) {
        control.querySelectorAll('option[data-bookmark]').forEach(function (option) {
          if (!option.selected) option.remove();
        });
      });
      var signed = selectedContent.size > 0;
      var unavailable = signed && (!content || Array.from(selectedContent.values()).some(
        state => !Object.hasOwn(stateLabels, state)));
      var matchesContent = signed && !unavailable ? content.matching(Object.fromEntries(selectedContent)) : null;

      if (sortMode !== lastSort) {
        sortRows(sortMode);
        lastSort = sortMode;
      }

      var visibleCount = 0;

      rows.forEach(function (row) {
        var rowOrigin = row.getAttribute('data-origin') || '';
        var rowKind = row.getAttribute('data-kind') || '';
        var rowBranches = (row.getAttribute('data-branch') || '').split(' ');
        var rowSearch = (row.getAttribute('data-search') || '').toLowerCase();

        var matchOrigin = (origin === 'all' || rowOrigin === origin);
        var matchKind = (kind === 'all' || rowKind === kind);
        var matchBranch = (branch === 'all' || rowBranches.indexOf(branch) !== -1);
        var matchQuery = true;

        if (query) {
          var terms = query.split(/\s+/);
          matchQuery = terms.every(function (term) {
            return rowSearch.indexOf(term) !== -1;
          });
        }

        if (!unavailable && matchOrigin && matchKind && matchBranch && matchQuery &&
            (!matchesContent || matchesContent(row.dataset.contentVector))) {
          row.style.display = '';
          visibleCount++;
        } else {
          row.style.display = 'none';
        }
      });

      if (countEl) {
        countEl.textContent = visibleCount;
        countEl.parentElement.hidden = unavailable;
      }
      if (totalEl) totalEl.textContent = totalRows;
      if (emptyResults) emptyResults.hidden = unavailable || visibleCount !== 0;
      if (contentStatus) {
        contentStatus.hidden = Boolean(content) && !unavailable;
        if (!contentStatus.hidden) contentStatus.textContent = unavailable
          ? 'Results for the selected content filters are unavailable. Clear the filters to browse all concepts.'
          : 'Content filters are unavailable. You can still search and sort the concepts.';
      }

      // Update URL search parameters without reloading
      var url = new URL(window.location.href);
      var params = url.searchParams;
      ['q', 'sort', 'origin', 'kind', 'branch'].forEach(function (key) { params.delete(key); });
      featureKeys.forEach(function (key) {
        if (selectedContent.has(key)) params.set('content-' + key, selectedContent.get(key));
        else params.delete('content-' + key);
      });
      if (typed) params.set('q', typed);
      if (sortMode && sortMode !== 'name-asc') params.set('sort', sortMode);
      if (origin !== 'all') params.set('origin', origin);
      if (kind !== 'all') params.set('kind', kind);
      if (branch !== 'all') params.set('branch', branch);

      window.history.replaceState(window.history.state, '', url);
    }

    // Populate from URL params on initial load
    function restore() {
      var urlParams = new URLSearchParams(window.location.search);
      if (searchInput) searchInput.value = urlParams.get('q') || '';
      [[sortSelect, 'sort'], [originSelect, 'origin'], [kindSelect, 'kind'],
        [branchSelect, 'branch']].forEach(function (pair) {
        var control = pair[0];
        if (!control) return;
        control.value = urlParams.get(pair[1]) || control.options[0].value;
        if (control.selectedIndex < 0) control.selectedIndex = 0;
      });
      selectedContent.clear();
      featureKeys.forEach(function (key) {
        var state = urlParams.get('content-' + key);
        if (state) selectedContent.set(key, state);
      });
      contentControls.forEach(function (control) {
        var key = control.dataset.contentFilter;
        var state = selectedContent.get(key) || '';
        control.value = state;
        if (control.selectedIndex < 0) {
          var known = Object.hasOwn(stateLabels, state);
          var label = known ? stateLabels[state] : 'Unsupported content state';
          label += content && known ? ' (' + cohortCounts[key][state] + ')' : ' (count unavailable)';
          var option = new Option(label, state, false, true);
          option.dataset.bookmark = '';
          control.add(option);
        }
        var details = control.closest('details');
        if (control.value && details) details.open = true;
      });
      applyFilters();
    }

    // Event listeners
    if (searchInput) searchInput.addEventListener('input', applyFilters);
    if (sortSelect) sortSelect.addEventListener('change', applyFilters);
    if (originSelect) originSelect.addEventListener('change', applyFilters);
    if (kindSelect) kindSelect.addEventListener('change', applyFilters);
    if (branchSelect) branchSelect.addEventListener('change', applyFilters);
    contentControls.forEach(function (control) {
      control.addEventListener('change', function () {
        var key = control.dataset.contentFilter;
        if (control.value) selectedContent.set(key, control.value);
        else selectedContent.delete(key);
        applyFilters();
      });
    });

    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        if (searchInput) searchInput.value = '';
        if (sortSelect) sortSelect.value = 'name-asc';
        if (originSelect) originSelect.value = 'all';
        if (kindSelect) kindSelect.value = 'all';
        if (branchSelect) branchSelect.value = 'all';
        selectedContent.clear();
        contentControls.forEach(function (control) { control.value = ''; });
        applyFilters();
      });
    }

    window.addEventListener('popstate', restore);
    restore();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initBrowser);
  } else {
    initBrowser();
  }
})();
