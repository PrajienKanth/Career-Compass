"""
Starter code for the Java and C coding-practice problems.

Java and C read their test input from standard input as plain text
(the code runner converts each test case with ``to_stdin_text``):

    list value  -> a line with its length, then a line with the items
    other value -> one line

and print the answer in JSON form (``[0,1]``, ``true``, ``["a","b"]``).
"""

JAVA_STARTERS = {

"p1": """import java.util.*;

public class Main {

    public static void main(String[] args) {

        // Two Sum
        // Input: n, then n integers (nums), then target.
        // Output: the two indices, printed like [0, 1].

        Scanner in = new Scanner(System.in);

        int n = in.nextInt();
        int[] nums = new int[n];

        for (int i = 0; i < n; i++) {
            nums[i] = in.nextInt();
        }

        int target = in.nextInt();

        // Write your solution here.

        int[] result = {};

        System.out.println(Arrays.toString(result));
    }
}
""",

"p2": """import java.util.*;

public class Main {

    public static void main(String[] args) {

        // Reverse String
        // Input: n, then n characters separated by spaces.
        // Output: the reversed characters as a JSON array of
        // strings, for example ["o","l","l","e","h"].

        Scanner in = new Scanner(System.in);

        int n = in.nextInt();
        String[] s = new String[n];

        for (int i = 0; i < n; i++) {
            s[i] = in.next();
        }

        // Write your solution here.

        String[] result = s;

        StringBuilder out = new StringBuilder("[");

        for (int i = 0; i < result.length; i++) {
            if (i > 0) out.append(",");
            out.append("\\"").append(result[i]).append("\\"");
        }

        out.append("]");

        System.out.println(out);
    }
}
""",

"p3": """import java.util.*;

public class Main {

    public static void main(String[] args) {

        // FizzBuzz
        // Input: n.
        // Output: the sequence 1..n as a JSON array of strings,
        // for example ["1","2","Fizz"].

        Scanner in = new Scanner(System.in);

        int n = in.nextInt();

        // Write your solution here.

        List<String> result = new ArrayList<>();

        StringBuilder out = new StringBuilder("[");

        for (int i = 0; i < result.size(); i++) {
            if (i > 0) out.append(",");
            out.append("\\"").append(result.get(i)).append("\\"");
        }

        out.append("]");

        System.out.println(out);
    }
}
""",

"p4": """import java.util.*;

public class Main {

    public static void main(String[] args) {

        // Palindrome Number
        // Input: x.
        // Output: true or false.

        Scanner in = new Scanner(System.in);

        int x = in.nextInt();

        // Write your solution here.

        boolean result = false;

        System.out.println(result);
    }
}
""",

"p5": """import java.util.*;

public class Main {

    public static void main(String[] args) {

        // Valid Parentheses
        // Input: a string s made of ()[]{} characters.
        // Output: true or false.

        Scanner in = new Scanner(System.in);

        String s = in.hasNext() ? in.next() : "";

        // Write your solution here.

        boolean result = false;

        System.out.println(result);
    }
}
""",
}

JAVA_DEFAULT = """import java.util.*;

public class Main {

    public static void main(String[] args) {

        Scanner in = new Scanner(System.in);

        // Write your solution here.

    }
}
"""

C_STARTERS = {

"p1": """#include <stdio.h>

int main() {

    /* Two Sum
     * Input: n, then n integers (nums), then target.
     * Output: the two indices, printed like [0,1].
     */

    int n;
    int nums[1000];
    int target;

    scanf("%d", &n);

    for (int i = 0; i < n && i < 1000; i++) {
        scanf("%d", &nums[i]);
    }

    scanf("%d", &target);

    /* Write your solution here. */

    int first = 0;
    int second = 0;

    printf("[%d,%d]", first, second);

    return 0;
}
""",

"p2": """#include <stdio.h>

int main() {

    /* Reverse String
     * Input: n, then n characters separated by spaces.
     * Output: the reversed characters as a JSON array of
     * strings, for example ["o","l","l","e","h"].
     */

    int n;
    char s[1000];

    scanf("%d", &n);

    for (int i = 0; i < n && i < 1000; i++) {
        scanf(" %c", &s[i]);
    }

    /* Write your solution here (reverse s). */

    printf("[");

    for (int i = 0; i < n; i++) {
        if (i > 0) printf(",");
        printf("\\"%c\\"", s[i]);
    }

    printf("]");

    return 0;
}
""",

"p3": """#include <stdio.h>

int main() {

    /* FizzBuzz
     * Input: n.
     * Output: the sequence 1..n as a JSON array of strings,
     * for example ["1","2","Fizz"].
     */

    int n;

    scanf("%d", &n);

    printf("[");

    for (int i = 1; i <= n; i++) {

        if (i > 1) printf(",");

        /* Write your solution here: print each item in quotes. */
        printf("\\"%d\\"", i);
    }

    printf("]");

    return 0;
}
""",

"p4": """#include <stdio.h>

int main() {

    /* Palindrome Number
     * Input: x.
     * Output: true or false.
     */

    int x;

    scanf("%d", &x);

    /* Write your solution here. */

    int result = 0;

    printf("%s", result ? "true" : "false");

    return 0;
}
""",

"p5": """#include <stdio.h>

int main() {

    /* Valid Parentheses
     * Input: a string s made of ()[]{} characters.
     * Output: true or false.
     */

    char s[1000];

    if (scanf("%999s", s) != 1) {
        s[0] = '\\0';
    }

    /* Write your solution here. */

    int result = 0;

    printf("%s", result ? "true" : "false");

    return 0;
}
""",
}

C_DEFAULT = """#include <stdio.h>

int main() {

    /* Write your solution here. */

    return 0;
}
"""
