import Thing, { shared, helper as help, alias, first, second } from './shared.js';
import * as everything from './shared.js';

const answer = hoisted(shared);

function hoisted(value, { deep: [inner = 2, ...others] = [] } = {}, ...rest) {
  if (value) {
    var lifted = inner + others.length + rest.length + arguments.length;
  }
  return lifted;
}

class Board extends Thing {
  #secret = 1;
  static made = Board.name;
  static {
    const local = 1;
    Board.local = local;
  }
  get secret() {
    return this.#secret;
  }
  ['computed' + first]() {
    return new.target;
  }
}

const Named = class Inner {
  self() {
    return Inner;
  }
};

const named = function recurse(n) {
  return n ? recurse(n - 1) : 0;
};

let counter = 0;
const { a, b: renamed, ...restOf } = { a: 1, b: 2, c: 3 };
const [one, , three = one, ...tail] = [1, 2, 3];
const shorthand = { counter, a, renamed, restOf, tail, three, [second]: second };

outer: for (const item of [1, 2]) {
  for (let i = 0; i < item; i += 1) {
    if (i) continue outer;
    if (item > 1) break outer;
  }
}

switch (counter) {
  case 0: {
    const inCase = 1;
    counter += inCase;
    break;
  }
  default:
    counter = 2;
}

try {
  help(alias);
} catch ({ message }) {
  window.console.log(message);
} finally {
  counter += 1;
}

try {
  everything.helper(1);
} catch (err) {
  console.error(err);
}

if (typeof maybeGlobal === 'undefined') counter += 1;

const timer = setTimeout(() => clearTimeout(timer), 10);
const every = setInterval(() => clearInterval(every), 10);
requestAnimationFrame(() => document.body?.append(`${answer}`));
fetch(location.href).then((r) => r.json()).catch(() => null);
const url = new URL(import.meta.url);

export { counter, shorthand, Named, named, url };
export default Board;
