def _fizz(n):
    return ["FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i)
            for i in range(1, n + 1)]


def _t(args, expected):
    return {"args": args, "expected": expected}


CODING = [
    {"topic": "Strings", "fn_name": "reverse_words", "sig": "def reverse_words(s):",
     "text": "Write reverse_words(s) that returns the words of s in reverse order, joined by single spaces.",
     "tests": [_t(["hello world"], "world hello"), _t(["a b c"], "c b a"),
               _t(["single"], "single"), _t(["  many   spaces here "], "here spaces many")]},
    {"topic": "Strings", "fn_name": "is_palindrome", "sig": "def is_palindrome(s):",
     "text": "Write is_palindrome(s) that returns True if s reads the same forwards and backwards, ignoring case and any character that is not a letter or digit.",
     "tests": [_t(["A man, a plan, a canal: Panama"], True), _t(["race a car"], False),
               _t([""], True), _t(["No lemon, no melon"], True)]},
    {"topic": "Strings", "fn_name": "count_vowels", "sig": "def count_vowels(s):",
     "text": "Write count_vowels(s) that returns how many vowels (a, e, i, o, u, in any case) are in s.",
     "tests": [_t(["Hello"], 2), _t(["xyz"], 0), _t(["AEIOU"], 5), _t([""], 0)]},
    {"topic": "Arrays", "fn_name": "second_largest", "sig": "def second_largest(nums):",
     "text": "Write second_largest(nums) that returns the second largest distinct value in the list, or None if there are fewer than two distinct values.",
     "tests": [_t([[3, 1, 4, 1, 5]], 4), _t([[5, 5, 5]], None), _t([[10, 9]], 9), _t([[-1, -2, -3]], -2)]},
    {"topic": "Problem solving", "fn_name": "fizzbuzz", "sig": "def fizzbuzz(n):",
     "text": "Write fizzbuzz(n) that returns a list of strings for 1 to n. Use 'Fizz' for multiples of 3, 'Buzz' for multiples of 5, 'FizzBuzz' for both, otherwise the number as a string.",
     "tests": [_t([3], _fizz(3)), _t([5], _fizz(5)), _t([15], _fizz(15)), _t([1], _fizz(1))]},
    {"topic": "Problem solving", "fn_name": "max_subarray", "sig": "def max_subarray(nums):",
     "text": "Write max_subarray(nums) that returns the largest sum of any contiguous part of the list (the list is never empty).",
     "tests": [_t([[-2, 1, -3, 4, -1, 2, 1, -5, 4]], 6), _t([[1]], 1),
               _t([[5, 4, -1, 7, 8]], 23), _t([[-3, -1, -2]], -1)]},
]

# (topic, question, keywords). "a|b" means either word counts as a match.
INTERVIEW = {
    "Backend Developer": [
        ("SQL", "What is the difference between an INNER JOIN and a LEFT JOIN?",
         ["inner", "left", "match", "null", "all rows|every row|all records"]),
        ("Databases", "What is a primary key, and why do we create indexes?",
         ["unique", "identif", "index", "faster|speed|performance", "lookup|search|query"]),
        ("APIs", "Explain what a REST API is and name the common HTTP methods.",
         ["http", "get", "post", "put|patch", "delete", "stateless|resource"]),
        ("Security", "How should a backend store user passwords?",
         ["hash", "salt|bcrypt|argon", "plain", "verify|compare"]),
        ("Python", "What is the difference between a list and a tuple in Python?",
         ["mutable", "immutable", "tuple", "list", "change|modify"]),
        ("Databases", "What is database normalisation and why is it used?",
         ["redundan|duplicate", "table", "anomal", "normal form|1nf|2nf|3nf", "relationship|foreign key"]),
    ],
    "Frontend Developer": [
        ("JavaScript", "Explain the difference between var, let and const.",
         ["var", "let", "const", "scope|block", "reassign|hoist"]),
        ("React", "What is the virtual DOM and why does React use it?",
         ["virtual", "dom", "diff|compar|reconcil", "update|render", "fast|efficien|performance"]),
        ("React", "What are React hooks? Name two and say what they do.",
         ["hook", "usestate|state", "useeffect|effect", "function component|functional", "lifecycle|side effect"]),
        ("CSS", "How do CSS flexbox and CSS grid differ?",
         ["flex", "grid", "one dimension|one-dimension|row or column|single axis|1d",
          "two dimension|two-dimension|rows and columns|2d", "layout"]),
        ("JavaScript", "What is a Promise and how are async and await related to it?",
         ["promise", "async", "await", "pending|resolve|reject", "callback|asynchronous|non-blocking"]),
        ("HTML", "Why does semantic HTML matter?",
         ["semantic", "accessib", "seo|search engine", "screen reader|readab|maintain", "header|nav|article|section|footer"]),
    ],
    "Data Analyst": [
        ("SQL", "What is the difference between WHERE and HAVING in SQL?",
         ["where", "having", "group by|aggregate|group", "before|after", "row|filter"]),
        ("SQL", "Explain GROUP BY with an example.",
         ["group", "aggregate|sum|count|avg", "column", "each|per|category", "select"]),
        ("Statistics", "What is the difference between mean and median, and when is the median better?",
         ["mean|average", "median", "outlier", "skew", "middle"]),
        ("Python", "What is a pandas DataFrame and how do you handle missing values?",
         ["pandas", "dataframe|table", "missing|null|nan", "fillna|fill|impute|mean", "dropna|drop|remove"]),
        ("Visualization", "How do you choose between a bar chart and a line chart?",
         ["bar", "line", "categor|compar", "time|trend", "over time"]),
        ("Statistics", "What is correlation, and why does correlation not imply causation?",
         ["correlat", "causation|cause", "relationship", "confound|third|another factor|coincid", "variable"]),
    ],
}