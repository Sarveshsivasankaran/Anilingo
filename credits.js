'use strict';

const bySeries = new Map();
const sourcesList = document.getElementById('sources');

for (const { collection: series, sourceLabel, sourceUrl } of Object.values(PUBLISHERS)) {
  if (!bySeries.has(series)) {
    const item = document.createElement('li');
    const name = document.createElement('h3');
    name.textContent = series;
    const links = document.createElement('div');
    bySeries.set(series, links);
    item.append(name, links);
    sourcesList.append(item);
  }
  const link = document.createElement('a');
  link.href = sourceUrl;
  link.textContent = sourceLabel;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  bySeries.get(series).append(link);
}

document.getElementById('return').addEventListener('click', () => {
  if (history.length > 1) {
    history.back();
  } else {
    window.close();
    setTimeout(() => location.replace('index.html'), 150);
  }
});
