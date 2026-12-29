from matplotlib.figure import Figure


def array_to_image(matrix, io):
    # A Figure without pyplot needs no display and is safe in server threads.
    figure = Figure()
    axes = figure.subplots()
    axes.imshow(matrix, interpolation="nearest", aspect="equal", cmap="hot")
    axes.axis("off")
    figure.savefig(io, format="png", bbox_inches="tight", dpi=600)
