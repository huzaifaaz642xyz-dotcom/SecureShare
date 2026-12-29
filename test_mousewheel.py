
import tkinter as tk

root = tk.Tk()
root.title("Touchpad Scroll Test")
root.geometry("500x350")

text = tk.Text(root, font=("Arial", 12))
text.pack(fill="both", expand=True)

for i in range(1, 101):
    text.insert("end", f"This is test line number {i}\n")


def detect_touchpad_scroll(event):
    dx, dy = root.tk.splitlist(
        root.tk.call("::tk::PreciseScrollDeltas", event.delta)
    )

    print("TouchpadScroll detected!")
    print("Horizontal:", dx, "Vertical:", dy)


root.bind_all("<TouchpadScroll>", detect_touchpad_scroll)

root.mainloop()
